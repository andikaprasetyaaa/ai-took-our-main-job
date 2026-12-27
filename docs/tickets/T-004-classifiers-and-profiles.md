# T-004: Classifiers and Interest Profiles

- **Status:** DONE
- **Depends On:** T-002
- **Scope / Files:**
  - `src/doomscroller/adapters/classifiers/__init__.py`
  - `src/doomscroller/adapters/classifiers/metadata.py`
  - `src/doomscroller/adapters/classifiers/clip_topic.py`
  - `src/doomscroller/adapters/classifiers/composite.py`
  - `src/doomscroller/adapters/classifiers/simulation.py`

## Acceptance Criteria
- [x] `MetadataKeywordClassifier` scores hashtags, caption keywords, creator allow/block lists without sensitive demographic inference.
- [x] `ClipTopicClassifier` lazily imports optional CLIP dependencies and fails gracefully with clear instructions when absent.
- [x] `CompositeClassifier` combines weighted metadata and optional visual topic classifiers.
- [x] `SimulationClassifier` supports deterministic test sequences.

## Progress Log
- 2026-12-27: Ticket created.
- 2026-12-27: Implemented all 4 classifier adapters. Verified via `test_classifiers.py` (2/2 passed).
