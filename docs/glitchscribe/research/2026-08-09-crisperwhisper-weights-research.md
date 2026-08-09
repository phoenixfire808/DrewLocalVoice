# CrisperWhisper 2.0 Weights Research — 2026-08-09

## Question

Identify a strong CrisperWhisper checkpoint for GlitchScribe, verify its official source, platform compatibility, licensing, storage requirements, and local load behavior, then acquire the selected weights without changing the production ASR default.

## Discovery boundary

The preferred local SearXNG service at `http://127.0.0.1:8888` was unavailable during this run. No cloud search engine was substituted. Because the model registry and upstream project are primary sources, the fallback used direct official Hugging Face, GitHub, arXiv, and Nyra Labs URLs only.

## Sources reviewed

1. [Official Large model card](https://huggingface.co/nyralabs/CrisperWhisper2.0_large) — identifies Large as the best open-quality standard model, documents verbatim/intended modes, word timings, longform continuation, hallucination mitigation, and speculative decoding.
2. [Official CrisperWhisper repository](https://github.com/nyrahealth/CrisperWhisper) — confirms the upstream implementation and project scope.
3. [Official API documentation](https://github.com/nyrahealth/CrisperWhisper/blob/main/DOCS.md) — confirms four standard sizes, backend capability differences, Windows Transformers support, Linux x86_64 CTranslate2 support, and the standard-vs-Pro license distinction.
4. [Research paper](https://arxiv.org/abs/2607.18934) — describes controllable transcription policy, verbatim/intended activation, and supervised word-level timing.
5. [Nyra Verbatim Speech Benchmark](https://www.nyra-labs.com/research/nyra-verbatim-speech-benchmark) — documents typed disfluency metrics instead of relying only on WER and explains the benchmark’s limitations and conventions.
6. [Attention-to-aligner research](https://www.nyra-labs.com/research/attention-to-aligner) — explains the supervised cross-attention word-timing method and reports approximately 29.6 ms read-speech and 40.6 ms conversational boundary error for CrisperWhisper 2.0.
7. [Nyra CrisperWhisper 2.0 release page](https://www.nyra-labs.com/crisperwhisper) — summarizes model behavior, longform continuation, hallucination mitigation, and published comparison claims.

## Candidate comparison

| Checkpoint | Official description | Weight file | Decision |
|---|---|---:|---|
| `CrisperWhisper2.0_large` | Best open quality | 3,086,843,114 bytes | **Selected** |
| `CrisperWhisper2.0_medium` | Near-large quality / tradeoff | 1,527,894,410 bytes | fallback if memory/latency requires |
| `CrisperWhisper2.0_turbo` | Fastest; some quality degradation; recommended draft | 1,617,907,538 bytes | future speculative draft |
| `CrisperWhisper2.0_small` | Smallest | 483,575,002 bytes | already present; draft/low-resource option |
| `*_pro` | Nyra’s best/proprietary-data models | not selected | commercial-license-only |

## Recommendation

Use the **standard Large** checkpoint for quality-first GlitchScribe trials. It is the official best open-quality option and matches the existing adapter’s `crisperwhisper:large` contract. Use the Windows `transformers` backend for the first integration; the official docs identify the faster CTranslate2 fork as Linux x86_64-only, while the Transformers backend is portable to Windows.

Do not use Pro weights without a separate commercial-license decision. The standard weights are governed by Nyra Health’s non-commercial research license; commercial use requires a license.

## Acquired artifact

- Repository: `nyralabs/CrisperWhisper2.0_large`
- Resolved revision: `4eb58cd4e1fc1659a58c56d8a05464bc2be1b98f`
- Local path: `D:\\DrewLocalVoice\\models\\crisperwhisper\\CrisperWhisper2.0_large`
- Files: 31 including Hugging Face local metadata
- Total local size: 3,092,527,017 bytes (2.88 GiB)
- `model.safetensors`: 3,086,843,114 bytes
- Incomplete files: none
- License file: present as `LICENSE.md`

## Verification receipt

The installed project environment loaded the checkpoint successfully with:

- backend: `transformers`
- compute type: `float16`
- device: CUDA device 0 (RTX 5060 Ti)
- result: `CrisperWhisperModel` constructed successfully

The load emitted only the Transformers deprecation warning for `torch_dtype` and an `encoder_blank_head` unexpected-key report; the model load completed successfully. No production GlitchScribe configuration was changed and the default faster-whisper backend remains the rollback path.

## Challenger research: Qwen3-ASR-1.7B

Qwen3-ASR-1.7B is the strongest credible clean-dictation challenger found in the GitHub/Hugging Face sweep. The official Qwen project reports 2.69% average offline WER and 3.33% average streaming WER across its listed English/Chinese benchmarks, with 52 languages/dialects, unified streaming/offline inference, and long-audio support. Timestamp output uses the companion Qwen3-ForcedAligner-0.6B model. The weights and official code are Apache 2.0.

This is not a verbatim-equivalent replacement for CrisperWhisper: the official material does not claim explicit filler, repetition, stutter, or vocal-event preservation. It is a candidate for the clean/intended dictation lane, while CrisperWhisper remains the quality-first verbatim lane.

### Acquired candidate

- Repository: `Qwen/Qwen3-ASR-1.7B`
- Resolved revision: `7278e1e70fe206f11671096ffdd38061171dd6e5`
- Local path: `D:\\Qwen3-ASR-1.7B`
- Files: 27 including Hugging Face local metadata
- Total local size: 4,703,117,575 bytes (4.38 GiB)
- Shards: 4,220,320,824 bytes + 478,200,688 bytes
- Incomplete files: none
- Required config, tokenizer, processor, generation, and shard-index files: present

### Runtime boundary

The official project recommends a fresh isolated Python 3.12 environment with `qwen-asr`; its Transformers and vLLM runtimes should not be installed into GlitchScribe’s current production environment until dependency compatibility and GPU memory are measured. The current app and CrisperWhisper default remain unchanged.

## Updated integration strategy

1. Keep **Nemotron 3.5 ASR Streaming 0.6B** for low-latency partial streaming; the project already contains a strict local-files-only Nemotron backend and the full model weight file is already present in `C:\\Users\\Drew\\Downloads`.
2. Test **Qwen3-ASR-1.7B** as a clean/intended final-decoding candidate in an isolated runtime.
3. Keep **CrisperWhisper 2.0 Large** as the verbatim/filler/stutter/word-timing candidate.
4. Select the production path only after one bounded real-audio comparison using the same GlitchScribe fixture and one live dictation smoke.

## Next integration gate

Before changing the default ASR backend, configure the explicit D: model path in a reversible profile change, run a focused real-audio smoke against the existing `StreamResult` contract, compare verbatim/intended output and word timings, then perform one live dictation smoke. Keep the current faster-whisper profile as the immediate rollback option.
