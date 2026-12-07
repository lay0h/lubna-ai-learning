# Offline educational tokenizer

This is an actual small SentencePiece BPE tokenizer, trained on the included original teaching corpus (48 authored interest sentences and 5 extra word examples), not a pretrained language model and not the actual LABNA chatbot tokenizer. Its small vocabulary deliberately illustrates variable segmentation and may yield many pieces or byte fallback on novel text. It is not intended for production NLP quality or for generating text.

The bundled model was created with SentencePiece, `model_type=bpe`, requested `vocab_size=420`, `character_coverage=1.0`, `byte_fallback=True`, `normalization_rule_name=identity`, `hard_vocab_limit=False`, `shuffle_input_sentence=False`, and `num_threads=1`. The manifest records its fingerprint and runtime version. No assessment text or child data was used to fit it. Use the included model rather than retraining on student inputs. Runtime dependencies must be reviewed against the repository's lockfile and licensing; no unapproved downloads.

Python API:
```python
import sentencepiece as spm
sp = spm.SentencePieceProcessor(model_file="tokenizer/labna_demo_ar.model")
text = "وكتابنا"
ids = sp.encode(text, out_type=int)
pieces = sp.id_to_piece(ids)
decoded = sp.decode(ids)
```
The actual included model produces `▁وك` and `تابنا` for this word, not the illustrative morphological split `و | كتاب | نا`. The leading ▁ is a whitespace/boundary marker. Display the actual pieces; do not teach these as grammar rules. Byte fallback can produce `<0xNN>` pieces, which are byte representations; select readable curated examples for the first lesson. The included vectors are regression fixtures only, not a substitute for live computation. For arbitrary whitespace, the tokenizer may normalize spacing even with identity normalization; only promise exact reconstruction for the tested curated examples.
