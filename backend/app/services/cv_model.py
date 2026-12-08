"""Optional T07 MobileNetV2 feature extraction and sklearn classifier runtime."""

from __future__ import annotations

import hashlib
import os
import tempfile
import time
from collections.abc import Callable
from pathlib import Path
from threading import Event
from uuid import UUID

from app.services.cv_dataset import CVSelection, DatasetRegistry


class CVTrainingCancelled(Exception):
    pass


class CVTrainingTimeout(Exception):
    pass


class CVRuntimeUnavailable(Exception):
    pass


MODEL_CONFIG = {
    "backbone": "MobileNetV2",
    "backbone_weights": "imagenet",
    "backbone_trainable": False,
    "feature_dimension": 1280,
    "classifier": "LogisticRegression",
    "feature_scaling": "StandardScaler",
    "solver": "lbfgs",
    "C": 1.0,
    "max_iter": 1000,
    "class_weight": None,
    "random_state": 42,
}
PREPROCESSING_CONFIG = {
    "image_size": [224, 224],
    "color_mode": "RGB",
    "resize_method": "aspect_ratio_preserving_padding",
    "resampling": "bilinear",
    "padding_color": [0, 0, 0],
    "dtype": "uint8",
    "normalization": "MobileNetV2 preprocess_input",
}


def _runtime():
    try:
        import joblib
        import numpy as np
        from PIL import Image, ImageOps
        from sklearn.linear_model import LogisticRegression
        from sklearn.metrics import (
            accuracy_score,
            classification_report,
            confusion_matrix,
            f1_score,
        )
        from sklearn.pipeline import make_pipeline
        from sklearn.preprocessing import StandardScaler
        from tensorflow.keras.applications import MobileNetV2
        from tensorflow.keras.applications.mobilenet_v2 import preprocess_input
    except ImportError as exc:
        raise CVRuntimeUnavailable(
            "Install ai/computer-vision/requirements.txt in the training worker."
        ) from exc
    return {
        "joblib": joblib,
        "np": np,
        "Image": Image,
        "ImageOps": ImageOps,
        "accuracy_score": accuracy_score,
        "classification_report": classification_report,
        "confusion_matrix": confusion_matrix,
        "f1_score": f1_score,
        "make_pipeline": make_pipeline,
        "StandardScaler": StandardScaler,
        "LogisticRegression": LogisticRegression,
        "MobileNetV2": MobileNetV2,
        "preprocess_input": preprocess_input,
    }


def train_cv_model(
    *,
    registry: DatasetRegistry,
    selection: CVSelection,
    run_id: UUID,
    model_dir: Path,
    cancel_event: Event,
    budget_seconds: int,
    report: Callable[[str, int], None],
) -> dict:
    """Train from selected train assets, then evaluate fixed validation and test splits."""
    runtime = _runtime()
    np = runtime["np"]
    started = time.monotonic()
    deadline = started + budget_seconds

    def checkpoint():
        if cancel_event.is_set():
            raise CVTrainingCancelled()
        if time.monotonic() >= deadline:
            raise CVTrainingTimeout()

    def image_array(record):
        checkpoint()
        path = registry.verify_asset(record)
        with runtime["Image"].open(path) as source:
            image = source.convert("RGB")
            image = runtime["ImageOps"].pad(
                image,
                (224, 224),
                method=runtime["Image"].Resampling.BILINEAR,
                color=(0, 0, 0),
                centering=(0.5, 0.5),
            )
            return np.asarray(image, dtype=np.float32)

    def extract(records, stage, start_progress, end_progress, backbone):
        features = []
        labels = []
        batch_size = 16
        total = len(records)
        for offset in range(0, total, batch_size):
            checkpoint()
            batch = records[offset : offset + batch_size]
            images = np.stack([image_array(record) for record in batch])
            images = runtime["preprocess_input"](images)
            vectors = backbone.predict(images, verbose=0)
            checkpoint()
            features.extend(vectors)
            labels.extend(record["class_name"] for record in batch)
            completed = min(offset + len(batch), total)
            progress = start_progress + int(
                (end_progress - start_progress) * completed / total
            )
            report(stage, progress)
        return np.asarray(features, dtype=np.float32), np.asarray(labels, dtype=str)

    checkpoint()
    report("loading_backbone", 5)
    backbone = runtime["MobileNetV2"](
        input_shape=(224, 224, 3),
        include_top=False,
        weights="imagenet",
        pooling="avg",
    )
    backbone.trainable = False
    if int(backbone.output_shape[-1]) != 1280:
        raise RuntimeError("Unexpected MobileNetV2 feature dimension.")
    checkpoint()

    train_x, train_y = extract(
        selection.training_records, "extracting_training_features", 10, 30, backbone
    )
    validation_x, validation_y = extract(
        selection.validation_records, "extracting_validation_features", 30, 50, backbone
    )
    test_x, test_y = extract(
        selection.test_records, "extracting_test_features", 50, 70, backbone
    )

    checkpoint()
    report("fitting_classifier", 75)
    classifier = runtime["make_pipeline"](
        runtime["StandardScaler"](),
        runtime["LogisticRegression"](
            solver="lbfgs",
            C=1.0,
            max_iter=1000,
            random_state=42,
        ),
    )
    classifier.fit(train_x, train_y)
    checkpoint()

    def metrics(features, labels):
        predictions = classifier.predict(features)
        return {
            "accuracy": float(runtime["accuracy_score"](labels, predictions)),
            "macro_f1": float(
                runtime["f1_score"](
                    labels,
                    predictions,
                    labels=list(selection.classes),
                    average="macro",
                    zero_division=0,
                )
            ),
            "classification_report": runtime["classification_report"](
                labels,
                predictions,
                labels=list(selection.classes),
                target_names=list(selection.classes),
                output_dict=True,
                zero_division=0,
            ),
            "confusion_matrix": runtime["confusion_matrix"](
                labels, predictions, labels=list(selection.classes)
            ).tolist(),
        }

    report("evaluating_validation", 82)
    validation_metrics = metrics(validation_x, validation_y)
    checkpoint()
    report("evaluating_held_out_test", 90)
    test_predictions = classifier.predict(test_x)
    test_probabilities = classifier.predict_proba(test_x)
    test_metrics = metrics(test_x, test_y)
    prediction_records = [
        {
            "asset_id": record["asset_id"],
            "actual_label": str(actual),
            "predicted_label": str(predicted),
            "confidence": float(probabilities.max()),
            "correct": bool(actual == predicted),
        }
        for record, actual, predicted, probabilities in zip(
            selection.test_records,
            test_y,
            test_predictions,
            test_probabilities,
            strict=True,
        )
    ]
    train_metrics = metrics(train_x, train_y)

    checkpoint()
    model_id = f"t07-{selection.category_id}-{run_id}"
    model_root = Path(model_dir).expanduser().resolve()
    repository_root = Path(__file__).resolve().parents[3]
    if model_root == repository_root or repository_root in model_root.parents:
        raise ValueError("T07 model artifacts must be stored outside the repository.")
    if (
        model_root == registry.root
        or model_root in registry.root.parents
        or registry.root in model_root.parents
    ):
        raise ValueError(
            "T07 model artifacts must be separate from the dataset workspace."
        )
    run_dir = model_root / str(run_id)
    run_dir.mkdir(parents=True, exist_ok=True)
    artifact = run_dir / "classifier.joblib"
    descriptor, temporary = tempfile.mkstemp(
        prefix=".classifier-", suffix=".tmp", dir=run_dir
    )
    os.close(descriptor)
    try:
        runtime["joblib"].dump(
            {
                "model_id": model_id,
                "classifier": classifier,
                "classes": list(selection.classes),
                "model_config": MODEL_CONFIG,
                "preprocessing": PREPROCESSING_CONFIG,
                "dataset_id": selection.dataset_id,
                "dataset_version": selection.dataset_version,
                "manifest_sha256": selection.manifest_sha256,
                "selection_mode": selection.selection_mode,
                "training_class_counts": selection.training_class_counts,
            },
            temporary,
        )
        os.replace(temporary, artifact)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    model_sha256 = hashlib.sha256(artifact.read_bytes()).hexdigest()
    duration = time.monotonic() - started
    checkpoint()
    report("completed", 100)

    return {
        "model_id": model_id,
        "model_sha256": model_sha256,
        "artifact_path": str(artifact),
        "duration_seconds": duration,
        "model_config": MODEL_CONFIG,
        "preprocessing": PREPROCESSING_CONFIG,
        "training_class_counts": {
            class_name: sum(
                record["class_name"] == class_name
                for record in selection.training_records
            )
            for class_name in selection.classes
        },
        "selection_mode": selection.selection_mode,
        "metrics": {
            "training": train_metrics,
            "validation": validation_metrics,
            "test": test_metrics,
        },
        "test_split_sha256": selection.split_hashes["test"],
        "predictions": prediction_records,
        "test_evaluated": True,
        "student_mastery_emitted": False,
        "camera_required": False,
    }
