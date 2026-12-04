# FUDOOL | فُضول — Visual Intelligence, Grade 4
## Technical Design & Development Guide

**الفئة:** 9–10 سنوات | **النطاق:** 3 دروس، 11 شاشة | **المدة التعليمية المستهدفة:** 24–35 دقيقة

**الحالة:** مواصفات تقنية مقترحة للتطوير، وليست نظاماً منفذاً أو نتائج تجارب فعلية. المحتوى التعليمي المتفق عليه هو الأساس؛ أما اختيار الـ framework والنموذج وحجم البيانات وواجهات الربط أدناه فهي توصيات قابلة للتعديل بعد الاتفاق مع الفريق.

## 1. الهدف والنطاق

تجربة عربية تفاعلية تتدرج من فهم الصورة الرقمية إلى تدريب مصنف صور حقيقي ثم التحقيق في أخطائه وتحسينه. تتغير الأمثلة حسب اهتمامات الطالب، بينما تبقى الأهداف والتقييمات موحدة. يحتفظ الطالب بمكافآته السابقة عند فتح مهارات جديدة. لا يتطلب المسار كاميرا أو بيانات شخصية للأطفال أو LLM أو RAG خاصاً به؛ يمكن ربطه بمساعد فُضول العام لاحقاً.

| الدرس | الشاشات | التقنية الأساسية | المكافأة |
|---|---|---|---|
| How AI Sees (10–15 دقيقة) | Through AI Eyes; Pixel Discovery; Colour Lab; Resolution Challenge; Skill Unlocked | Canvas, RGB, image resizing | Pixel Vision Goggles |
| How AI Recognises (7–10 دقائق) | Pattern Detective; Train & Test Your AI; Skill Unlocked | Supervised image classification, transfer learning | Pattern Vision |
| Why AI Makes Mistakes (7–10 دقائق) | AI Investigation; Fix Your AI; Skill Unlocked | Data diversity, retraining, evaluation, fairness | Fair Vision / Vision Explorer |

## 2. Technology stack — الأدوات والمكتبات

| الطبقة | الأداة الموصى بها | الاستخدام | الأولوية |
|---|---|---|---|
| Frontend | HTML5, CSS3, JavaScript (ES modules) | واجهات RTL وتفاعلات المختبر | أساسي |
| Frontend framework | React + Vite | مكونات مشتركة إذا اعتمدها الفريق؛ ليس شرطاً | اختياري |
| Graphics | Canvas 2D API, SVG | قراءة البكسلات، الرسم، التكبير، الرسوم التوضيحية | أساسي |
| Backend | Python 3.11, FastAPI, Uvicorn | API للتدريب والتوقع والتقييم | موصى به |
| Validation | Pydantic | التحقق من المدخلات ومخططات البيانات | أساسي مع FastAPI |
| Deep learning | TensorFlow / Keras | نموذج MobileNetV3Small مجمد + رأس تصنيف قابل للتدريب | موصى به |
| Numerical processing | NumPy | مصفوفات الصور والـ embeddings | أساسي |
| Image processing | Pillow | فك الصور والتحجيم وتحويل RGB | أساسي |
| Evaluation | scikit-learn | Accuracy, confusion matrix, per-class recall | أساسي |
| Analysis | Pandas, Matplotlib | فحص البيانات ونتائج التجارب في notebooks | اختياري |
| Database | SQLite محلياً؛ PostgreSQL عند الدمج إن اعتمده الفريق | التقدم والمكافآت وبيانات جلسات التدريب | حسب المنصة |
| Persistence | pathlib, JSON, ملفات .keras أو أوزان الرأس | حفظ نسخ النماذج وملفات البيانات | أساسي |
| Testing | pytest, httpx, Playwright | اختبار النموذج والـ API والواجهة | موصى به |
| Development | VS Code, Jupyter, Git/GitHub | تطوير وتجارب وإدارة الإصدارات | أساسي |
| API testing | FastAPI Swagger UI / Postman | اختبار endpoints | موصى به |
| Deployment | Docker | بيئة تشغيل قابلة للتكرار | اختياري |
| UI/UX | Figma | تصميم الواجهات والمكونات المشتركة | لاحقاً |

**غير مطلوب للـ MVP:** YOLO (المهمة تصنيف صورة لا تحديد مواقع أجسام)، OpenCV (Pillow وCanvas يكفيان)، Grad-CAM (ليس جزءاً من الدرس المعتمد)، PyTorch بالتوازي مع TensorFlow، GPU لكل طالب، vector database أو LLM خاص بالمسار. يمكن استخدام OpenCV أو Grad-CAM لاحقاً إذا أضيف هدف تعليمي واضح.

### إعداد البيئة المقترح

```bash
python -m venv .venv
# Windows PowerShell
.venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install --upgrade pip
pip install tensorflow numpy pillow scikit-learn fastapi "uvicorn[standard]" python-multipart pytest httpx
# Optional research tools
pip install pandas matplotlib jupyter
pip freeze > requirements.txt
```

```bash
# بعد إنشاء backend/app/main.py
uvicorn backend.app.main:app --reload
# إذا اختار الفريق React بدلاً من HTML مستقل
npm create vite@latest frontend -- --template react
```

هذه أوامر تأسيسية وليست مشروعاً جاهزاً للتشغيل. يجب اختبار توافق TensorFlow مع نظام التشغيل وتثبيت الإصدارات المجربة في requirements.txt وملف lock للواجهة. على Windows يمكن البدء بـ CPU؛ لا تفترض دعم GPU الأصلي.

## 3. Architecture — بنية النظام

```mermaid
flowchart TD
    P[Student profile and interests] --> F[Arabic lesson frontend]
    F --> L1[Lesson 1: Canvas labs]
    F --> API[FastAPI]
    API --> DS[Curated dataset manifest]
    API --> FE[Frozen feature extractor]
    FE --> H[Trainable classification head]
    H --> V1[Model V1]
    V1 --> L3[Investigation and retraining]
    L3 --> V2[Model V2]
    V1 --> E[Fixed evaluation set]
    V2 --> E
    F --> A[Assessment engine]
    A --> DB[Shared progress and rewards service]
    DB --> AV[Avatar progression]
```

الدرس الأول يعمل في المتصفح. الدرس الثاني يرسل اختيارات البيانات والرسم إلى API. الدرس الثالث يسترجع V1 وبيانات تدريبه ويُنشئ V2 دون الكتابة فوق V1. يحفظ نظام المنصة التقدم والمهارات، ولا يتولى نموذج التصنيف منح المكافآت.

## 4. Data strategy — مصادر البيانات

### 4.1 صور تعليمية للدرس الأول

صور PNG/JPEG واضحة مرخصة أو من تصميم الفريق. اقتراح 5 صور لكل اهتمام (30 صورة لستة اهتمامات)، وليس شرطاً للـ MVP. استخدم صوراً محلية لتجنب CORS وتغير الروابط. احتفظ بالمصدر والترخيص واسم المؤلف إن لزم. مصادر محتملة: [Openverse](https://openverse.org/)، [Pixabay](https://pixabay.com/). لا تفترض أن كل صورة مجانية لإعادة التوزيع.

### 4.2 بيانات التصنيف للدرسين الثاني والثالث

**التوصية:** ابدأ بفئتين من الرسومات لكل اهتمام مدعوم. استخدم [Google Quick, Draw! Dataset](https://github.com/googlecreativelab/quickdraw-dataset) كمرشح أول لأنه أقرب إلى الرسم داخل Canvas من الصور الفوتوغرافية. تتوفر بيانات bitmap بحجم 28×28؛ تحقق من أسماء الفئات والترخيص قبل التنزيل. لا تحمل المجموعة الكاملة؛ اختر الفئات والعينات المطلوبة فقط.

| الاهتمام | الفئات المقترحة (تحقق من توفرها) |
|---|---|
| Space | rocket / planet (يمكن استخدام رسومات كواكب من الفريق إن لم تتوفر فئة مناسبة) |
| Sports | soccer ball / basketball (اختبر إمكانية تمييزهما في الرسومات؛ بديل racket / ball) |
| Animals | cat / dog |
| Vehicles | car / bicycle |
| Nature | tree / flower |
| Gaming | game controller / computer (تحقق من توفر الفئات) |

ابدأ باهتمام واحد فقط قبل التوسع. لا تخلط صوراً فوتوغرافية ورسومات عشوائياً في مصنف واحد. بدائل للتوسع في نشاط الصور: [CIFAR-10](https://www.cs.toronto.edu/~kriz/cifar.html)، [Fruits-360](https://github.com/Horea94/Fruit-Images-Dataset). COCO ليس ضرورياً للتصنيف الثنائي الحالي.

### 4.3 تقسيم البيانات والتجربة المضبوطة

اقتراح تجريبي لكل زوج فئات، يُعدل بعد الاختبار:

- Base training pool: 40–100 رسمة لكل فئة؛ متوازنة عددياً، مع تنوع محدود ومدروس في اتجاه الصواريخ لتجربة الدرس الثالث.
- Student labelling: 6–12 أمثلة ظاهرة للطالب من مجموعة التدريب؛ يضيفها الطالب فعلياً إلى مجموعة التدريب. باقي الأمثلة الأساسية معروفة التصنيف مسبقاً ويُوضح وجودها للطالب.
- Improvement pool: 20–40 رسمة إضافية لكل فئة، منها خيارات متنوعة وأخرى متشابهة؛ يختار الطالب ثلاث صور ظاهرة، ويمكن أن تمثل كل صورة مجموعة أمثلة مشابهة إذا شرحنا ذلك بوضوح. لا تضف بيانات خفية بناء على الإجابة دون توضيح.
- Validation: 20 رسمة لكل فئة لضبط الإعدادات قبل النشر، لا تُستخدم للتدريب.
- Fixed evaluation: 30 رسمة لكل فئة على الأقل، تتضمن اتجاهات عادية وغير مألوفة. ثلاث صور فقط تظهر في النشاط، لكن التقرير التقني يستخدم المجموعة الكاملة.
- افصل الرسومات الأصلية قبل أي augmentation؛ لا تضع نسخاً محورة من الرسمة نفسها في التدريب والاختبار. ثبّت IDs والتقسيم والـ seed. احتفظ بمجموعة اختبار نهائية إضافية لا تُعرض أثناء تحسين النموذج إذا أردت تقديراً مستقلاً للتعميم.

الأعداد أهداف أولية وليست ضماناً للأداء. إذا لم تظهر مشكلة واضحة في V1 فلا تزور النتائج؛ عدّل السيناريو في مرحلة البحث أو اعرض نتيجة النموذج كما هي واستخدم مثالاً افتراضياً موسوماً بوضوح.

### 4.4 Dataset manifest

```json
{
  "id": "space_rocket_001",
  "path": "datasets/space/rocket/001.png",
  "label": "rocket",
  "interest": "space",
  "split": "train_base",
  "orientation": "upright",
  "source_id": "original_001",
  "source": "team_created",
  "license": "record_actual_license"
}
```

احتفظ بتصنيف الفئات وترتيبها ثابتين في جميع نسخ النموذج. بيانات الاختبار لا تظهر ضمن خيارات الإضافة إلى التدريب.

## 5. Lesson 01 — How AI Sees

| الشاشة | التنفيذ | معيار القبول |
|---|---|---|
| Through AI Eyes | عرض الصورة الأصلية وقيم RGB الفعلية لجزء منها باستخدام getImageData؛ سؤال تمهيدي غير محسوب | الأرقام مأخوذة من الصورة نفسها |
| Pixel Discovery | Canvas للتكبير 1–8×، شبكة عند التكبير، اختيار البكسل باللمس أو الماوس | اللون والإحداثيات والقيم تتطابق مع البكسل الأصلي |
| Colour Lab | ثلاثة sliders من 0 إلى 255؛ CSS rgb؛ مطابقة الأصفر والسماوي والأبيض | تحديث فوري؛ تفسير خلط الضوء لا الأصباغ |
| Resolution Challenge | Downsampling للصورة الأصلية إلى 4،8،16،32 (64 اختياري)؛ عرض nearest-neighbour؛ تخمين الصورة | عدد البكسلات صحيح، وكل مستوى من الأصل |
| Skill Unlocked | 3 أسئلة: pixels، RGB، عدد البكسلات والتفاصيل؛ إعادة المحاولة | 3/3 تفتح Pixel Vision مرة واحدة |

### Canvas implementation notes

```javascript
// sourceCtx: canvas بالحجم الأصلي، وليس canvas العرض المكبر
const [r, g, b, alpha] = sourceCtx.getImageData(x, y, 1, 1).data;
viewCtx.imageSmoothingEnabled = false;
// sourceCanvas هو الأصل، وviewCanvas هو سطح العرض
viewCtx.drawImage(sourceCanvas, 0, 0, viewCanvas.width, viewCanvas.height);
```

- استخدم `getBoundingClientRect()` لتحويل إحداثيات اللمس/الماوس إلى إحداثيات Canvas ثم اعكس تحويل zoom/pan؛ احصر الإحداثيات ضمن حدود الصورة.
- تعامل مع devicePixelRatio حتى لا تتغير إحداثيات البكسلات على الشاشات عالية الكثافة.
- ارسم شبكة العرض فوق الصورة دون تعديل المصدر. استخدم صوراً معتمة أو ادمج الشفافية على خلفية ثابتة.
- عند downsampling استخدم Canvas صغيراً مع smoothing أو Pillow `Image.Resampling.BOX`؛ عند العرض المكبر أوقف smoothing. لا تدّع استعادة تفاصيل من صورة منخفضة الدقة.
- RGB challenge: يمكن اعتماد هامش ±5 لكل قناة مع إظهار القيم المستهدفة أو استخدام المطابقة الدقيقة مع تلميحات. لا تعتمد على اللون وحده لإبلاغ النجاح.

## 6. Lesson 02 — How AI Recognises

### 6.1 Model selection

| الخيار | المزايا | القيود |
|---|---|---|
| Small CNN from scratch | مناسب للرسومات 28×28، تعلم جميع الأوزان، سهل الشرح | يحتاج بيانات وتجارب أكثر؛ زمن التدريب والأداء غير مضمونين |
| Frozen MobileNetV3Small + Dense head | إعادة استخدام features، تدريب رأس صغير، caching للـ embeddings | pretrained على صور طبيعية؛ قد لا يناسب الرسومات جيداً |
| TensorFlow.js browser training | لا يحتاج إرسال الرسم للخادم، تدريب محلي | اختلاف أداء الأجهزة وإدارة النموذج؛ يحتاج stack مختلفاً |

**التوصية الأولية:** قارن Small CNN مع frozen MobileNetV3Small على بيانات الرسومات نفسها في notebook. اعتمد MobileNetV3Small إذا أثبت سرعة وأداء مناسبين، وإلا استخدم CNN الصغير. لا تدرب شبكة عميقة كاملة لكل طالب. لا تستخدم نتائج مقارنة غير منفذة.

### 6.2 Preprocessing pipeline

1. فك الصورة باستخدام Pillow والتحقق من نوعها وحجمها؛ دمج الشفافية على خلفية بيضاء.
2. توحيد polarity (خط داكن على خلفية فاتحة) بين Quick Draw ورسومات الطالب؛ تحقق بصرياً من البيانات قبل التحويل.
3. قص مساحة الرسم مع هامش مناسب، الحفاظ على aspect ratio، padding إلى مربع؛ لا تدور الصورة تلقائياً لأن الاتجاه جزء من التجربة.
4. MobileNet: RGB 96×96، float32 بقيم 0–255 عند `include_preprocessing=True`. لا تقسم على 255 مرة أخرى. CNN: grayscale 28×28 وقيم 0–1.
5. طبّق نفس preprocessing في التدريب والتوقع والتقييم. خزّن preprocessing version.
6. ارفض الرسم الفارغ، وأظهر رسالة تطلب رسم شيء قبل الاختبار. المصنف الثنائي لا يعرف جميع الأشياء؛ لا تعرض ثقته كدليل يقيني.

### 6.3 Reference implementation — MobileNetV3

```python
import numpy as np
import tensorflow as tf
from tensorflow import keras

# Run once per service process; download weights during setup.
extractor = keras.applications.MobileNetV3Small(
    input_shape=(96, 96, 3), include_top=False,
    weights="imagenet", pooling="avg", include_preprocessing=True
)
extractor.trainable = False

def embed(images):
    return extractor.predict(np.asarray(images, dtype=np.float32), verbose=0)

def make_head(dim):
    model = keras.Sequential([
        keras.Input(shape=(dim,)),
        keras.layers.Dense(32, activation="relu"),
        keras.layers.Dense(2, activation="softmax")
    ])
    model.compile(optimizer=keras.optimizers.Adam(1e-3),
                  loss="sparse_categorical_crossentropy", metrics=["accuracy"])
    return model

# X_train: cached embeddings; y_train: integer labels 0/1.
# X_val and y_val are separate validation examples.
def train_head(X_train, y_train, X_val, y_val):
    head = make_head(X_train.shape[1])
    history = head.fit(X_train, y_train, validation_data=(X_val, y_val),
                       epochs=10, batch_size=16, verbose=0)
    return head, history.history
```

هذا skeleton للبحث وليس API جاهزاً. جرّب 5–15 epochs وbatch size 16 أو 32. اختر الإعدادات بناء على validation قبل نشر الدرس، وثبتها للمقارنة. احسب embeddings مسبقاً لكل الصور المعروفة، واستخدم cache مرتبطاً بإصدار الـ extractor والـ preprocessing. الرسم الجديد يحتاج embedding جديداً. لا تشارك رأس التصنيف القابل للتدريب بين الطلاب.

### 6.4 Baseline CNN alternative

```python
cnn = keras.Sequential([
    keras.Input(shape=(28, 28, 1)),
    keras.layers.Conv2D(16, 3, padding="same", activation="relu"),
    keras.layers.MaxPooling2D(),
    keras.layers.Conv2D(32, 3, padding="same", activation="relu"),
    keras.layers.MaxPooling2D(),
    keras.layers.Flatten(),
    keras.layers.Dense(32, activation="relu"),
    keras.layers.Dense(2, activation="softmax")
])
cnn.compile(optimizer="adam", loss="sparse_categorical_crossentropy",
            metrics=["accuracy"])
```

قارن النموذجين باستخدام نفس IDs والتقسيم والـ metrics وقياس الزمن. لا تخلط preprocessing بينهما.

### 6.5 Screen implementation

| الشاشة | المدخلات والتفاعل | التنفيذ والمخرجات |
|---|---|---|
| Pattern Detective | صور مرتبطة بالاهتمام واختيار الخصائص المشتركة | JSON + rule-based feedback؛ رسوم features مفاهيمية وليست feature maps فعلية |
| Train & Test — Label | تصنيف أمثلة إلى فئتين | التحقق من التصنيف وإضافة IDs الصحيحة إلى جلسة التدريب |
| Train & Test — Train | زر Train Model | إنشاء رأس مستقل وتدريبه فعلياً؛ عرض حالة job حقيقية، حفظ V1 وmanifest |
| Train & Test — Draw | Canvas باستخدام pointer events، Clear وTest | إرسال PNG عبر multipart؛ preprocessing ثم prediction؛ عرض الفئة والدرجات الفعلية |
| Skill Unlocked | ترتيب label/train/test، التعلم من الأمثلة، اختبار صورة جديدة | 3/3 بعد المحاولات تفتح Pattern Vision وتبقي Pixel Vision |

درجات softmax ليست احتمال صحة معايراً؛ استخدم عبارة «درجة توقع النموذج» ولا تعرض 92% ثابتة. اطلب من الطالب تحديد هل التوقع صحيح. لا تستخدم رسم الاختبار تلقائياً للتدريب.

## 7. Lesson 03 — Why AI Makes Mistakes

### Screen 01 — AI Investigation

- استرجاع V1 والـ manifest من الدرس السابق. اختبر ثلاث صور جديدة ثابتة، تشمل صاروخاً معتاداً وآخر مائلاً أو أفقياً.
- عرض التوقع الحقيقي بجانب التصنيف المرجعي؛ حساب عدد الصحيح والخاطئ.
- عرض عينات التدريب الأصلية والسؤال عن السبب المحتمل (نقص تنوع الاتجاهات).
- لا تعتبر الخطأ دليلاً قاطعاً على السبب؛ التجربة التالية تختبر الفرضية. إذا لم يخطئ V1 اعرض ذلك بصدق، مع مثال تعليمي افتراضي منفصل إن لزم.

### Screen 02 — Fix Your AI

1. عرض ستة خيارات وإتاحة اختيار ثلاثة أمثلة إضافية (بعضها متكرر الاتجاه وبعضها متنوع).
2. تحقق من labels وأضف IDs المختارة إلى train manifest؛ حافظ على تمثيل الفئتين.
3. أنشئ V2 باستخدام نفس بنية V1 ونفس إعدادات التدريب والتهيئة قدر الإمكان؛ التوصية إعادة تدريب الرأس من البداية على البيانات الأصلية + الجديدة لعزل أثر البيانات. حفظ V1 دون تعديل.
4. اختبر V1 وV2 على نفس مجموعة التقييم الثابتة. اعرض نتائج الصور الثلاث للطفل، ومقاييس المجموعة الكاملة في التقرير التقني.
5. لا تضمن تحسناً؛ إذا بقي الأداء أو انخفض، ناقش سبباً محتملاً واسمح بمحاولة أخرى.

**Data augmentation:** اختياري في مرحلة إعداد البيانات، باستخدام Pillow أو Keras RandomRotation/RandomZoom/RandomTranslation. لا تستخدم rotation augmentation تلقائياً في V1 إذا كان نقص الاتجاه هو الفرضية التعليمية. لا تغير مجموعة الاختبار، ولا تحول رسومات الاختبار إلى بيانات تدريب. إذا أضفت augmentation في V2 فوثق ذلك باعتباره تغييراً إضافياً؛ الأفضل تثبيت كل شيء عدا البيانات في المقارنة الأساسية.

### Evaluation code

```python
from sklearn.metrics import accuracy_score, confusion_matrix, classification_report

def evaluate(head, X_test, y_test):
    pred = head.predict(X_test, verbose=0).argmax(axis=1)
    return {
        "accuracy": float(accuracy_score(y_test, pred)),
        "confusion_matrix": confusion_matrix(y_test, pred, labels=[0, 1]).tolist(),
        "per_class": classification_report(y_test, pred, labels=[0, 1],
                                           output_dict=True, zero_division=0),
        "predictions": pred.tolist()
    }
```

احسب أيضاً accuracy لكل مجموعة اتجاه (upright/rotated) مع عدد العينات. فرق الأداء بين الاتجاهات ليس بحد ذاته دليلاً على ظلم اجتماعي. ثلاث صور ليست تقديراً موثوقاً لدقة النموذج العامة. كرر تجارب البحث ببذور متعددة ودوّن المتوسط والتباين وزمن التدريب.

### Fair AI Challenge — نشاط توعوي

سيناريو افتراضي لنظام إشارات اليد يعمل مع بعض ألوان البشرة دون غيرها. استخدم SVG أو emoji أو رسوماً مرخصة، وJSON للأسئلة والنتائج الافتراضية. لا تدرب نموذجاً على الأطفال ولا تجمع صور أيديهم أو لون بشرتهم. لا تدّع أن التنوع وحده يضمن العدالة؛ يجب اختبار الأداء مع مختلف المستخدمين والتحقق من التصميم وإتاحة بديل عند الحاجة.

### Screen 03 — Skill Unlocked

ثلاثة مواقف: التحقيق في الخطأ، اختيار بيانات متنوعة، اتخاذ قرار مسؤول عند عدم عدالة النظام. Rule-based assessment، إعادة محاولة بلا عقوبة، 3/3 تفتح Fair Vision / Responsible AI Shield. لقب Vision Explorer عند اكتمال المهارات الثلاث، وليس بمجرد إنهاء آخر شاشة.

## 8. API & integration contract (proposed)

| Method / endpoint | المدخلات | المخرجات |
|---|---|---|
| POST /vision/sessions | interest, grade | session_id, class labels, dataset version |
| GET /vision/sessions/{id}/samples | phase | sample IDs, asset URLs, display metadata |
| POST /vision/sessions/{id}/labels | sample_id, label | validation feedback |
| POST /vision/sessions/{id}/train | confirmed sample IDs | job_id |
| GET /vision/jobs/{job_id} | job ID | queued/running/completed/failed, model_version |
| POST /vision/sessions/{id}/predict | model_version, PNG multipart | label, scores |
| POST /vision/sessions/{id}/retrain | base version, additional sample IDs | job_id |
| GET /vision/sessions/{id}/comparison | V1, V2 | per-image results, metrics, evaluation_set_id |
| POST /progress/assessments | lesson_id, answers | feedback, completion, unlocked rewards |

Endpoints مقترحة للتنسيق مع الفريق وليست موجودة حالياً. استخدم auth الخاص بالمنصة، واستخرج هوية الطالب من الجلسة الموثقة لا من student_id يرسله المتصفح. تحقق من ملكية كل session/job/model. استخدم IDs للصور المعروفة بدلاً من إرسال ملفاتها مراراً. التدريب CPU-bound: استخدم worker/queue محدودة، لا تحجب event loop. في MVP يمكن استخدام worker محلي واحد؛ عند التوسع استخدم نظام queue مناسباً. أضف timeout، retry، وحالة فشل مفهومة؛ لا تعرض تقدم تدريب مزيفاً.

```json
{
  "session_id": "example_session",
  "model_version": "v1",
  "class_labels": ["rocket", "planet"],
  "prediction": "rocket",
  "scores": {"rocket": 0.81, "planet": 0.19},
  "preprocessing_version": "draw_v1"
}
```

الأرقام أعلاه مثال على صيغة الاستجابة فقط. خزّن مع كل نسخة: dataset manifest/hash، ترتيب الفئات، extractor version، إعدادات التدريب، seed، metrics، وقت الإنشاء، ومرجع الأوزان. خزّن الرأس فقط إذا كان extractor ثابتاً. لا تقبل مسارات ملفات من المستخدم.

## 9. Personalisation, assessment & avatar

- Rule-based mapping من interest إلى asset pack وclass pair. عند عدم توفر اهتمام استخدم حزمة افتراضية واضحة. ثبّت الحزمة خلال الدرسين 2 و3 لضمان توافق النموذج.
- افصل المحتوى العربي عن المنطق باستخدام JSON: screen_id، dialogue_ar، instructions_ar، questions، feedback، asset_id. دعم RTL وkeyboard navigation واللمس والتباين وعدم الاعتماد على اللون وحده.
- Assessment engine مشترك: validate answers على الخادم عند منح مكافآت دائمة، سجل المحاولات لأغراض تعليمية فقط، لا تعاقب إعادة المحاولة. لا تمنح مهارة اعتماداً على accuracy النموذج لأن الطالب قد يفهم المفهوم رغم ضعف النموذج.
- Rewards idempotent: قيد فريد لكل student/skill، احتفظ بالمكافآت السابقة. أسماء الإكسسوارات وتصميمها النهائي بالاتفاق مع الفريق.

```json
{
  "grade": 4,
  "track": "visual_intelligence",
  "lesson_id": "why_ai_makes_mistakes",
  "status": "completed",
  "assessment": {"correct_answers": 3, "total_questions": 3},
  "unlocked_skills": ["pixel_vision", "pattern_vision", "fair_vision"],
  "achievement": "vision_explorer"
}
```

## 10. Proposed repository structure

```text
fudool/
  frontend/
    src/visual-intelligence/grade4/
      lesson01/   # pixel, RGB, resolution modules
      lesson02/   # patterns, labels, drawing canvas, training UI
      lesson03/   # investigation, improvement, fairness UI
      shared/     # assessment, feedback, progress adapter
      content/    # Arabic JSON, question bank
    public/assets/vision/
  backend/app/
    main.py
    vision/
      routes.py
      schemas.py
      preprocessing.py
      feature_extractor.py
      training.py
      inference.py
      evaluation.py
      dataset.py
      model_store.py
      jobs.py
  data/
    manifests/
    README.md     # provenance, licenses, download instructions
  notebooks/
    01_dataset_exploration.ipynb
    02_model_comparison.ipynb
    03_diversity_experiment.ipynb
  tests/
  docs/
  requirements.txt
  .gitignore
  README.md
```

لا ترفع بيانات الأطفال أو الأسرار أو ملفات الجلسات أو datasets ضخمة إلى GitHub. أضف scripts لإعادة إنتاج تجهيز البيانات، واحفظ ملفات النماذج في تخزين مناسب.

## 11. Testing, performance & privacy

| الاختبار | معيار القبول المقترح |
|---|---|
| Pixel extraction | صورة اختبار بألوان معلومة؛ تطابق RGB والإحداثيات عند zoom واللمس |
| Resolution | الأبعاد وعدد البكسلات صحيحان؛ المصدر واحد |
| Dataset integrity | لا overlap بين source IDs في التقسيمات؛ labels صحيحة |
| Training | تغيير أوزان الرأس فعلياً؛ V1 مستقل لكل جلسة |
| Inference | نفس preprocessing وترتيب الفئات؛ رفض الملفات غير الصالحة والرسم الفارغ |
| Retraining | V1 محفوظ، V2 جديد، مجموعة تقييم ثابتة، نتائج فعلية |
| Performance | هدف أولي: تدريب الرأس خلال 10 ثوانٍ تقريباً بعد caching، prediction خلال ثانية تقريباً على جهاز النشر؛ قياس فعلي مطلوب |
| Integration | لا يمكن لطالب قراءة نموذج طالب آخر؛ مكافآت بلا تكرار |
| Accessibility | RTL، لوحة مفاتيح، لمس، نص بجانب اللون، رسائل قصيرة |
| Failure handling | فشل التدريب أو الشبكة لا يمنح مكافأة مزيفة؛ إعادة محاولة آمنة |

ضع حدوداً لحجم الملف وعدد البكسلات ووقت التدريب وعدد jobs لكل جلسة. لا تسجل محتوى الرسومات في logs. احذف الرسم بعد inference ما لم توجد حاجة تعليمية واضحة وسياسة احتفاظ وموافقة مناسبة. استخدم HTTPS في النشر، CORS محدد، وعدم إتاحة مجلدات النماذج للعامة. لا تحتاج إلى كاميرا أو تحليل الوجه أو بيانات ديموغرافية. اتفق مع الفريق على سياسة حماية بيانات الأطفال وموافقة ولي الأمر ومتطلبات الخصوصية المحلية قبل الإطلاق.

## 12. Development roadmap — ترتيب التنفيذ

- [ ] الاتفاق مع الفريق على frontend framework، backend، auth، progress/reward contract، interests، والـ UI components.
- [ ] بناء Lesson 01 كاملاً ببيانات صور فعلية واختبار Canvas.
- [ ] اختيار زوج فئات واحد، مراجعة الترخيص، إعداد manifest وتقسيم البيانات.
- [ ] Notebook: EDA، عرض العينات، فحص polarity والتوازن والتكرار.
- [ ] مقارنة CNN وMobileNetV3؛ قياس زمن التدريب والتوقع ومقاييس التقييم؛ اختيار النموذج.
- [ ] تجربة نقص تنوع الاتجاهات قبل/بعد التحسين، تثبيت مجموعة الاختبار وتوثيق النتائج.
- [ ] تنفيذ preprocessing وtraining وinference وevaluation كوحدات Python قابلة للاختبار.
- [ ] تنفيذ API وsession/model versioning وربط Train & Test Canvas.
- [ ] تنفيذ Investigation وFix Your AI ومقارنة V1/V2 الفعلية.
- [ ] تنفيذ Fair AI scenario والتقييمات والمكافآت والتخصيص.
- [ ] دمج المسار مع المنصة وتجربة الرحلة كاملة على الأجهزة المستهدفة.
- [ ] توثيق الإعداد والنتائج الفعلية والقيود، ثم التوسع إلى اهتمامات أخرى.

**MVP definition:** حزمة اهتمام واحدة تعمل من البداية للنهاية، تدريب حقيقي، رسم جديد وتوقع حقيقي، مقارنة V1/V2، تقييمات ومكافآت تراكمية. التوسع في الاهتمامات والرسوم المتقدمة يأتي بعد نجاح هذا المسار.

## 13. References & learning resources

روابط مرجعية للرجوع إليها أثناء التنفيذ؛ لم تُفحص إصداراتها أو تراخيص البيانات مباشرة في هذه الجولة. Day of AI هو الأساس التعليمي المتفق عليه، وليس مصدراً لهذه البنية البرمجية أو الأنشطة المخصصة.

- [Day of AI — Grade 4: Understanding AI Decisions and Human Responsibility](https://dayofai.org/units/grade-4-understanding-ai-decisions-and-human-responsibility) — مفاهيم البيانات والأنماط والعدالة والمسؤولية؛ تحقق من المواد الكاملة قبل التوثيق التعليمي النهائي.
- [MDN Canvas API](https://developer.mozilla.org/en-US/docs/Web/API/Canvas_API) — Canvas وpixel manipulation.
- [MDN getImageData](https://developer.mozilla.org/en-US/docs/Web/API/CanvasRenderingContext2D/getImageData).
- [TensorFlow transfer learning tutorial](https://www.tensorflow.org/tutorials/images/transfer_learning).
- [Keras MobileNet models](https://keras.io/api/applications/mobilenet/).
- [Quick Draw dataset](https://github.com/googlecreativelab/quickdraw-dataset).
- [Pillow documentation](https://pillow.readthedocs.io/).
- [scikit-learn model evaluation](https://scikit-learn.org/stable/modules/model_evaluation.html).
- [FastAPI documentation](https://fastapi.tiangolo.com/).
- [pytest documentation](https://docs.pytest.org/).

## 14. Decisions still open

النموذج النهائي وحجم البيانات والإصدارات وأداء التدريب لم تُختبر بعد. أمثلة نتائج التدريب في المحادثة كانت محاكاة وليست قياسات. بنية API والتخزين والإكسسوارات والتصميم البصري تحتاج موافقة الفريق. هذا الملف دليل تقني شامل؛ النصوص التعليمية الكاملة لكل شاشة وملف Research & Learning Journey التفصيلي يمكن توثيقهما بشكل مستقل أو دمجهما لاحقاً. لا يمثل هذا الملف تطبيقاً منفذاً أو شهادة توافق مع المنهج الرسمي.
