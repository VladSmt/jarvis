# Jarvis — Technical Specification (SRS)

**Project:** Jarvis Modular Voice Assistant  
**Version:** 1.1.0-draft  
**Date:** 2026-02-22  
**Author:** System Architect  
**Status:** Draft  

---

## Table of Contents

1. [Introduction](#1-introduction)  
2. [System Architecture](#2-system-architecture)  
3. [Module Specifications](#3-module-specifications)  
4. [Functional Requirements](#4-functional-requirements)  
5. [Tech Stack](#5-tech-stack)  
6. [Data Flow & Sequence Diagrams](#6-data-flow--sequence-diagrams)  
7. [Error Handling Strategy](#7-error-handling-strategy)  
8. [Non-Functional Requirements](#8-non-functional-requirements)  
9. [Configuration Management](#9-configuration-management)  
10. [Glossary](#10-glossary)  

---

## 1. Introduction

### 1.1 Purpose

This document defines the technical architecture, functional requirements, and engineering constraints for **Jarvis** — a modular, offline-first voice assistant targeting Windows desktops with full Ukrainian language support.

### 1.2 Scope

Jarvis captures microphone audio in real time, converts speech to text using an offline model, routes recognized text to the appropriate command handler through semantic matching, executes the associated action, and delivers audible feedback — all orchestrated from a Windows system tray icon. When the local NLU cannot match user input to a known command, the utterance is forwarded to a cloud-based LLM (OpenAI GPT) as an intelligent fallback.

### 1.3 Design Principles

| Principle | Description |
|---|---|
| **Modularity** | Every subsystem (STT, NLU, Audio, UI) is a self-contained module behind a clean interface. |
| **Offline-First** | Core recognition and routing must function without an internet connection. |
| **Hybrid-Online** | Cloud LLM fallback is available for complex queries but is never required for core commands. |
| **Low Latency** | End-to-end response time (speech → action) target: **< 800 ms** on commodity hardware. |
| **Extensibility** | New commands are added declaratively; no changes to the routing engine itself. |
| **Ukrainian Native** | All speech models, phrase dictionaries, and user-facing strings are Ukrainian-first. |

### 1.4 Target Platform

- **OS:** Windows 10 / 11 (x64)
- **Python:** 3.10+
- **Hardware:** Any machine with a working microphone and ≥ 4 GB RAM

---

## 2. System Architecture

### 2.1 High-Level Architecture Diagram

```
┌──────────────────────────────────────────────────────────────────────────────┐
│                           JARVIS APPLICATION                                │
│                                                                              │
│  ┌─ MAIN THREAD ──────────────────────────────────────────────────────────┐  │
│  │  pystray.Icon.run()  (Win32 message pump — MUST own the main thread)  │  │
│  │  System Tray UI ◄──── menu callbacks dispatched via queue ────────┐   │  │
│  └───────────────────────────────────────────────────────────────────┼───┘  │
│                                                                      │      │
│  ┌─ WORKER THREAD ("brain") ─────────────────────────────────────────┘──┐  │
│  │                                                                       │  │
│  │  ┌──────────┐   ┌──────────┐   ┌─────────────┐   ┌──────────────┐   │  │
│  │  │   STT    │──►│   NLU    │──►│   Command   │   │  LLM Client  │   │  │
│  │  │  Engine  │   │  Router  │   │  Executor   │   │  (OpenAI)    │   │  │
│  │  │ (Vosk)   │   │(Semantic)│   │  (Plugins)  │   │  (async I/O) │   │  │
│  │  └────┬─────┘   └────┬─────┘   └──────┬──────┘   └──────┬───────┘   │  │
│  │       │              │                 │                  │           │  │
│  │  ┌────┴─────┐        │          ┌──────┴──────┐           │           │  │
│  │  │Microphone│    NLU fallback──►│   Audio     │◄──────────┘           │  │
│  │  │ Stream   │    (llm_fallback) │   Output    │                      │  │
│  │  │(sound-   │                   │  (pygame)   │                      │  │
│  │  │ device)  │                   └─────────────┘                      │  │
│  │  └──────────┘                                                        │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
│                                                                              │
│  ┌─ ORCHESTRATOR (shared state, thread-safe queues) ─────────────────────┐  │
│  │         Lifecycle · Logging · Configuration · Events · Shutdown       │  │
│  └───────────────────────────────────────────────────────────────────────┘  │
└──────────────────────────────────────────────────────────────────────────────┘
```

### 2.2 Module Dependency Graph

```
pystray (UI)  ◄── main thread
  └──► Orchestrator (core)
         ├──► STT Engine (core)  ◄── worker thread
         │       └──► sounddevice (microphone capture)
         │       └──► vosk (offline recognition)
         ├──► NLU Router (core)
         │       └──► sentence-transformers (embeddings)
         │       └──► Command Registry (config)
         ├──► Command Executor (services)
         │       └──► Individual Command Plugins
         ├──► LLM Client (services)  ◄── network I/O
         │       └──► openai (GPT API)
         ├──► Hotkey Listener (core)  ◄── keyboard hook thread
         │       └──► keyboard (global hotkey)
         └──► Audio Output (services)
                 └──► pygame.mixer (playback)
```

### 2.3 Directory Structure

```
jarvis/
├── main.py                  # Application entry point
├── requirements.txt         # pip dependencies (runtime + dev)
├── config.yaml              # User-editable configuration
├── specifications/          # This document
│
├── core/                    # Core engine modules
│   ├── __init__.py
│   ├── orchestrator.py      # Application lifecycle & event loop
│   ├── stt_engine.py        # Vosk speech-to-text wrapper
│   └── nlu_router.py        # Semantic NLU + command routing
│
├── services/                # Service-layer modules
│   ├── __init__.py
│   ├── audio_output.py      # pygame.mixer audio playback
│   ├── command_executor.py  # Plugin loader & dispatcher
│   ├── llm_client.py        # OpenAI GPT fallback service
│   └── commands/            # Individual command plugins
│       ├── __init__.py
│       ├── light_commands.py
│       └── browser_commands.py
│
├── ui/                      # User interface
│   ├── __init__.py
│   └── tray_icon.py         # pystray system tray integration
│
├── assets/                  # Static assets
│   ├── icon.png             # Tray icon image
│   └── sounds/              # Feedback audio files
│       ├── activate.wav
│       ├── thinking.wav     # "Wait, sir..." confirmation
│       └── error.wav
│
├── model_uk/                # Vosk Ukrainian language model (pre-downloaded)
│
└── logs/                    # Runtime log output
    └── jarvis.log
```

### 2.4 Inter-Module Communication

All modules communicate through the **Orchestrator** acting as a mediator. No module holds a direct reference to another module; instead, the Orchestrator owns every subsystem instance and forwards events between them.

| From | To | Mechanism | Payload |
|---|---|---|---|
| Microphone Stream | STT Engine | `queue.Queue` (byte buffer) | Raw PCM audio chunks (`bytes`) |
| STT Engine | Orchestrator | Callback / Event | Recognized text (`str`) |
| Orchestrator | NLU Router | Direct method call | Recognized text (`str`) |
| NLU Router | Orchestrator | Return value | `(command_id, metadata)` tuple |
| Orchestrator | Command Executor | Direct method call | `command_id` (`str`) |
| Orchestrator | LLM Client | Direct method call (blocking on worker thread) | Unrecognized text (`str`) |
| LLM Client | Orchestrator | Return value | LLM response text (`str`) |
| Command Executor | Audio Output | Direct method call | Audio file path (`str`) |
| System Tray UI | Orchestrator | `queue.Queue` (thread-safe) | Control signal (`str`) |
| Keyboard Hook | Orchestrator | `threading.Event` | PTT activation signal |

### 2.5 Threading Architecture

> [!IMPORTANT]
> `pystray.Icon.run()` on Windows starts a Win32 message pump that **blocks the calling thread**. The main thread is therefore permanently owned by pystray. All STT, NLU, execution, and LLM work **must** run on background threads.

#### Thread Map

| Thread | Owner | Lifetime | Responsibility |
|---|---|---|---|
| **Main Thread** | `pystray.Icon.run()` | Application lifetime | Win32 message pump, tray icon rendering, menu callbacks. |
| **Worker Thread** ("brain") | `Orchestrator._run_loop()` | Application lifetime (daemon) | Drains recognized text from the STT queue, invokes NLU Router, dispatches commands, calls LLM Client. |
| **STT Thread** | `STTEngine._recognition_loop()` | Application lifetime (daemon) | Reads from `queue.Queue`, feeds `KaldiRecognizer`, emits phrases. |
| **sounddevice Callback Thread** | PortAudio (C-level) | While stream is open | Fires `_audio_callback`; pushes raw bytes into the queue. |
| **Keyboard Hook Thread** | `keyboard` library | Application lifetime (daemon) | Listens for the global PTT hotkey; sets a `threading.Event`. |

#### Thread Communication

```
  sounddevice callback ──► queue.Queue(audio) ──► STT Thread
  STT Thread ──► queue.Queue(text) ──► Worker Thread (brain)
  Tray menu callbacks ──► queue.Queue(signal) ──► Worker Thread
  Keyboard hook ──► threading.Event ──► Worker Thread
  Worker Thread ──► Orchestrator.set_state() ──► Tray (main thread icon update)
```

#### Design Rules

1. **No blocking calls on the main thread.** The main thread must only run `pystray`. Any work triggered by a menu callback is posted to the worker thread's queue.
2. **LLM network calls happen on the worker thread.** Since the worker thread is separate from both the main thread and the STT thread, a slow OpenAI request will never freeze the UI or stall audio capture.
3. **`threading.Event` (`shutdown_event`)** is the universal shutdown signal checked by every loop.

---

## 3. Module Specifications

### 3.1 STT Engine (`core/stt_engine.py`)

**Responsibility:** Capture live microphone audio and produce recognized Ukrainian text.

#### Design

| Aspect | Detail |
|---|---|
| **Audio Capture** | Non-blocking `sounddevice.RawInputStream` feeding a `queue.Queue`. |
| **Model** | Vosk small Ukrainian model (`model_uk/`), loaded once at startup. |
| **Sample Rate** | 16 000 Hz, mono, 16-bit signed integer PCM. |
| **Block Size** | 8 000 samples per block (~500 ms of audio). |
| **Recognition Loop** | Runs on a dedicated daemon thread; calls `KaldiRecognizer.AcceptWaveform()` per block. |
| **Output** | On phrase completion (silence detected), emits the `text` field from `recognizer.Result()`. |

#### Public Interface

| Method / Property | Description |
|---|---|
| `start()` | Opens the audio stream, starts the recognition thread. |
| `stop()` | Closes the audio stream, drains the queue, joins the thread. |
| `on_phrase_recognized` | Callback slot — invoked with `(text: str)` on each completed phrase. |
| `is_listening: bool` | Read-only property reflecting current stream state. |

#### Thread Safety

- The `queue.Queue` is inherently thread-safe and bridges the `sounddevice` callback thread with the recognition thread.
- The callback function (`_audio_callback`) must do no work beyond `queue.put()`.

---

### 3.2 NLU Router (`core/nlu_router.py`)

**Responsibility:** Map free-form Ukrainian text to a known `command_id` using a two-tier matching strategy.

#### Matching Strategy (Two-Tier)

```
Input Text
    │
    ▼
┌────────────────────┐     YES
│ Tier 1: Exact      │──────────► Return command_id
│ Dictionary Lookup  │           (method: "exact_match")
└────────┬───────────┘
         │ NO
         ▼
┌────────────────────┐     score > THRESHOLD
│ Tier 2: Semantic   │──────────► Return command_id
│ Cosine Similarity  │           (method: "semantic", score)
└────────┬───────────┘
         │ score ≤ THRESHOLD
         ▼
    Return (None, "llm_fallback")
    → Orchestrator forwards text to LLM Client
```

#### Tier 1 — Exact Dictionary Lookup

- A flat `dict[str, str]` mapping canonical Ukrainian phrases to `command_id` values.
- Input text is normalized: lowercased, stripped of leading/trailing whitespace and punctuation.
- **O(1)** average-case lookup.

#### Tier 2 — Semantic Similarity

| Parameter | Value |
|---|---|
| **Embedding Model** | `paraphrase-multilingual-MiniLM-L12-v2` (via `sentence-transformers`) |
| **Similarity Metric** | Cosine similarity (`sentence_transformers.util.cos_sim`) |
| **Threshold** | `0.55` (configurable) |
| **Embedding Cache** | All known phrases are pre-encoded at startup into a single tensor. |

#### Embedding Lifecycle

1. **Startup:** Load the transformer model (one-time cost, ~2-5 s).
2. **Startup:** Encode all phrases from the command registry into `command_embeddings` tensor.
3. **Runtime:** Each incoming utterance is encoded into a single vector; cosine similarity is computed against the cached tensor.
4. **Hot Reload (future):** If the command registry changes at runtime, `command_embeddings` must be re-computed.

#### Public Interface

| Method / Property | Description |
|---|---|
| `__init__(command_registry)` | Accepts a command registry dict; loads model & pre-encodes phrases. |
| `route(text: str) -> (str \| None, RoutingMeta)` | Returns `(command_id, metadata)` or `(None, metadata)`. |
| `threshold: float` | Readable/writable similarity threshold. |
| `reload_registry(registry)` | Re-indexes embeddings from a new registry. |

#### `RoutingMeta` Structure

| Field | Type | Description |
|---|---|---|
| `method` | `str` | `"exact_match"`, `"semantic"`, or `"llm_fallback"` |
| `matched_phrase` | `str \| None` | The dictionary phrase that was matched (Tier 2 only). |
| `score` | `float \| None` | Cosine similarity score (Tier 2 only). |

---

### 3.3 Audio Output (`services/audio_output.py`)

**Responsibility:** Play short audio feedback clips (activation chimes, error sounds, TTS output) with minimal latency.

#### Design

| Aspect | Detail |
|---|---|
| **Backend** | `pygame.mixer` initialized in a dedicated mode. |
| **Sample Rate** | 44 100 Hz (pygame default). |
| **Buffer Size** | 512 samples — critical for low latency. |
| **Format** | WAV files (uncompressed) for lowest decode overhead. |
| **Concurrency** | Playback runs on pygame's internal thread; the calling thread is not blocked. |

#### Public Interface

| Method | Description |
|---|---|
| `init()` | Initializes `pygame.mixer` with the configured buffer/sample-rate. |
| `play(file_path: str, block: bool = False)` | Plays a WAV file. If `block=True`, waits until playback finishes. |
| `stop()` | Immediately halts any playing audio. |
| `shutdown()` | Tears down the mixer subsystem. |

---

### 3.4 System Tray UI (`ui/tray_icon.py`)

**Responsibility:** Provide a non-intrusive Windows system tray presence with status indication and a context menu.

#### Tray Icon States

| State | Visual Indicator | Meaning |
|---|---|---|
| **Idle** | Grey microphone icon | Waiting for wake word / listening passively. |
| **Listening** | Green pulsing icon | Actively processing speech. |
| **Processing** | Yellow spinning icon | Executing a command. |
| **Error** | Red icon with exclamation | A subsystem has failed. |

#### Context Menu Structure

```
Jarvis v1.0.0
─────────────
● Status: Listening
─────────────
  Pause / Resume
  Settings...        (future)
─────────────
  View Logs
  About
─────────────
  Quit
```

#### Public Interface

| Method | Description |
|---|---|
| `create(icon_path, menu_actions)` | Creates and displays the tray icon. |
| `set_state(state: TrayState)` | Updates the icon and tooltip to reflect the given state. |
| `notify(title, message)` | Shows a Windows balloon/toast notification. |
| `destroy()` | Removes the icon from the tray. |

#### Threading Considerations

> [!IMPORTANT]
> `pystray.Icon.run()` **blocks the calling thread** and **must run on the main thread** on Windows. This is a hard architectural constraint.

- The main thread is **exclusively owned** by `pystray`. No other work runs on it.
- All menu callbacks are dispatched to the worker thread via a `queue.Queue`. The callback function merely calls `control_queue.put(signal)` and returns immediately.
- Icon state updates (`set_state()`) are called from the worker thread; `pystray` is thread-safe for `icon.icon` and `icon.title` property updates on Windows.

---

### 3.5 Command Executor (`services/command_executor.py`)

**Responsibility:** Load command plugins and dispatch execution based on `command_id`.

#### Plugin Contract

Each command plugin module must expose:

| Symbol | Type | Description |
|---|---|---|
| `COMMANDS` | `dict[str, Callable]` | Maps `command_id` → handler function. |

Handler function signature: `(context: CommandContext) -> None`

#### `CommandContext` Structure

| Field | Type | Description |
|---|---|---|
| `audio` | `AudioOutput` | Reference to the audio output service. |
| `recognized_text` | `str` | The original recognized utterance. |
| `routing_meta` | `RoutingMeta` | How the command was matched. |

#### Plugin Discovery

1. At startup, the executor scans `services/commands/` for Python modules.
2. Each module is imported; its `COMMANDS` dict is merged into a global dispatch table.
3. Duplicate `command_id` keys raise a `ConfigurationError` at startup (fail-fast).

---

### 3.6 Orchestrator (`core/orchestrator.py`)

**Responsibility:** Own the application lifecycle, wire modules together, coordinate the main event flow, and manage the worker thread.

#### Lifecycle Phases

| Phase | Actions |
|---|---|
| **1. Bootstrap** | Load configuration; initialize logging; validate model paths. |
| **2. Init** | Instantiate STT Engine, NLU Router, Command Executor, LLM Client, Audio Output, Hotkey Listener, Tray UI. |
| **3. Run** | Start STT stream; start worker thread; start hotkey listener; enter tray event loop (blocks main thread). |
| **4. Shutdown** | Signal `shutdown_event`; stop hotkey listener; stop STT stream; shut down LLM Client; shut down audio; destroy tray icon; flush logs. |

#### Startup Sequence

```
main.py
  │
  └──► Orchestrator.__init__()
         ├──1── Load config.yaml
         ├──2── Configure logging
         ├──3── AudioOutput.init()
         ├──4── NLURouter(command_registry)       [loads transformer model]
         ├──5── CommandExecutor(plugin_dir)        [scans & loads plugins]
         ├──6── LLMClient(api_key, model)          [validates config]
         ├──7── STTEngine(model_path, on_phrase=self._enqueue_phrase)
         ├──8── HotkeyListener(hotkey, on_press=self._handle_ptt)
         │
         ├──9── STTEngine.start()                  [daemon thread]
         ├──10── HotkeyListener.start()            [daemon thread]
         ├──11── WorkerThread.start()              [daemon thread — runs _run_loop()]
         │
         └──12── TrayIcon.create() + run()         [BLOCKS main thread]
```

#### Worker Thread Loop (`_run_loop`)

The worker thread runs an infinite loop that drains two queues:

1. **`phrase_queue`** — recognized text from the STT Engine.
2. **`control_queue`** — signals from tray menu callbacks and hotkey events.

For each phrase:
1. Route through NLU Router.
2. If `command_id` is not `None` → dispatch to Command Executor.
3. If `method == "llm_fallback"` → play "thinking" sound → call `LLMClient.ask(text)` → deliver response via Audio Output.

The loop checks `shutdown_event` on every iteration.

---

### 3.7 LLM Client (`services/llm_client.py`)

**Responsibility:** Send unrecognized user queries to the OpenAI GPT API and return the text response.

#### Design

| Aspect | Detail |
|---|---|
| **API** | OpenAI Chat Completions API (REST). |
| **Library** | `openai` Python SDK. |
| **Model** | Configurable; default: `gpt-3.5-turbo`. |
| **System Prompt** | Configurable preamble instructing the model to respond concisely in Ukrainian. |
| **Timeout** | Configurable per-request timeout (default: 15 s). |
| **Authentication** | API key loaded from `config.yaml` or the `OPENAI_API_KEY` environment variable. |

#### Public Interface

| Method | Description |
|---|---|
| `__init__(api_key, model, system_prompt, timeout)` | Configures the client; validates the API key is present. |
| `ask(user_text: str) -> str` | Sends the user's text to the LLM; returns the assistant's reply as a plain string. Blocking call — designed to run on the worker thread. |
| `is_available: bool` | Read-only property; `True` if an API key is configured. |

#### Error Handling

| Error Scenario | Handling |
|---|---|
| API key not configured | `is_available` returns `False`; `ask()` returns a fallback string ("LLM is not configured"). The system continues to operate in offline-only mode. |
| Network timeout / connection error | Catch `openai.APITimeoutError` / `openai.APIConnectionError`; log warning; return a user-friendly error string. |
| Rate limit / quota exceeded | Catch `openai.RateLimitError`; log warning; return a rate-limit message. |
| Unexpected API error | Catch `openai.APIError`; log full details; return generic error string. |

> [!NOTE]
> The LLM Client is a **best-effort fallback**. Its failure must never prevent core offline commands from functioning.

---

### 3.8 Hotkey Listener (`core/hotkey_listener.py`)

**Responsibility:** Listen for a global OS-level hotkey (Push-to-Talk) and notify the Orchestrator.

#### Design

| Aspect | Detail |
|---|---|
| **Library** | `keyboard` (OS-level hook, works even when the application is not focused). |
| **Default Hotkey** | `ctrl+alt+space` (configurable). |
| **Mechanism** | `keyboard.add_hotkey()` registers a callback on a background thread managed by the library. |
| **Callback** | Sets a `threading.Event` that the Orchestrator's worker thread monitors. |

#### Public Interface

| Method | Description |
|---|---|
| `__init__(hotkey, on_activate)` | Registers the hotkey with the given callback. |
| `start()` | Activates the listener. |
| `stop()` | Unregisters the hotkey and cleans up. |
```

---

## 4. Functional Requirements

### 4.1 Activation Modes

The system shall support **two mutually exclusive** activation modes, selectable via `config.yaml`. The dangerous "Always-Active" mode is explicitly **not supported** to prevent false positives during background conversations.

#### Mode A: Wake-Word Mode (default)

| ID | Requirement |
|---|---|
| **FR-WW-01** | The system shall support a configurable wake word (default: `"джарвіс"`). |
| **FR-WW-02** | Wake word detection shall use the same Vosk STT pipeline — no separate hotword engine. |
| **FR-WW-03** | The system shall listen passively until the wake word is detected; subsequent phrases within a configurable timeout window (default: 10 s) are routed to NLU. |
| **FR-WW-04** | Upon wake word detection, the system shall play an activation sound via Audio Output. |
| **FR-WW-05** | After the timeout window expires without new speech, the system shall return to passive listening and optionally play a deactivation sound. |

#### Mode B: Push-to-Talk (PTT) Mode

| ID | Requirement |
|---|---|
| **FR-PTT-01** | The system shall activate upon a configurable global OS hotkey press (default: `Ctrl+Alt+Space`). |
| **FR-PTT-02** | The hotkey shall be captured at the OS level via the `keyboard` library, functioning even when Jarvis is not the focused window. |
| **FR-PTT-03** | Upon hotkey press, the system shall play an activation sound and begin routing recognized phrases to NLU for the duration of the timeout window. |
| **FR-PTT-04** | In PTT mode, the Vosk STT pipeline still runs continuously, but recognized phrases are **discarded** unless the PTT hotkey has been pressed within the timeout window. |

### 4.2 Speech-to-Text

| ID | Requirement |
|---|---|
| **FR-STT-01** | The system shall perform speech recognition entirely offline using the Vosk Ukrainian model. |
| **FR-STT-02** | Audio capture shall be non-blocking; the main application thread must never be stalled by audio I/O. |
| **FR-STT-03** | The system shall process audio in 500 ms blocks (8 000 samples at 16 kHz). |
| **FR-STT-04** | On phrase completion (detected via Vosk's silence/boundary detection), the recognized text shall be forwarded to the NLU Router. |
| **FR-STT-05** | Partial recognition results shall be available as an optional debug/visualization feature. |

### 4.3 Command Routing (NLU)

| ID | Requirement |
|---|---|
| **FR-NLU-01** | The system shall first attempt an exact dictionary match (Tier 1) against the command registry. |
| **FR-NLU-02** | If Tier 1 fails, the system shall compute cosine similarity between the input embedding and all pre-encoded command phrase embeddings (Tier 2). |
| **FR-NLU-03** | A Tier 2 match is accepted only if the cosine similarity score exceeds the configurable threshold (default: `0.55`). |
| **FR-NLU-04** | The routing result shall include metadata: the matching method, the matched phrase (if any), and the similarity score (if applicable). |
| **FR-NLU-05** | If neither tier produces a match, the router shall return `(None, "llm_fallback")` to signal that the Orchestrator should forward the text to the LLM Client. It shall **not** play an error sound at this stage. |
| **FR-NLU-06** | The command registry shall be declarative (defined in configuration or plugin metadata), not hard-coded in the router. |

### 4.4 Command Execution

| ID | Requirement |
|---|---|
| **FR-CMD-01** | Each command shall be implemented as a discrete plugin inside `services/commands/`. |
| **FR-CMD-02** | Plugin discovery shall happen automatically at startup by scanning the commands directory. |
| **FR-CMD-03** | Command handlers shall receive a `CommandContext` providing access to audio output and routing metadata. |
| **FR-CMD-04** | Command execution shall not block the STT stream; long-running commands shall be dispatched to a worker thread. |
| **FR-CMD-05** | If a `command_id` has no registered handler, the system shall log a warning and play an error sound. |

### 4.5 Audio Feedback

| ID | Requirement |
|---|---|
| **FR-AUD-01** | The system shall play a distinct activation sound when the wake word is detected or the PTT hotkey is pressed. |
| **FR-AUD-02** | The system shall play a "thinking" confirmation sound (`thinking.wav`) when an utterance is forwarded to the LLM fallback. |
| **FR-AUD-03** | The system shall play a distinct error sound when the LLM Client returns an error or when a `command_id` has no registered handler. |
| **FR-AUD-04** | Individual commands may trigger their own audio feedback via the `CommandContext.audio` interface. |
| **FR-AUD-05** | Audio playback latency shall be minimized via a small mixer buffer (512 samples). |

### 4.6 System Tray Integration

| ID | Requirement |
|---|---|
| **FR-UI-01** | The application shall present a system tray icon upon startup. |
| **FR-UI-02** | The tray icon shall visually reflect the current application state (Idle, Listening, Processing, Error). |
| **FR-UI-03** | A right-click context menu shall offer: Pause/Resume listening, View Logs, About, and Quit. |
| **FR-UI-04** | Selecting "Quit" shall trigger a graceful shutdown of all subsystems. |
| **FR-UI-05** | The tray icon shall support Windows balloon/toast notifications for important events. |

### 4.7 LLM Fallback

| ID | Requirement |
|---|---|
| **FR-LLM-01** | When the NLU Router returns `"llm_fallback"`, the Orchestrator shall immediately play the "thinking" confirmation sound (`thinking.wav`). |
| **FR-LLM-02** | The Orchestrator shall then forward the original recognized text to the LLM Client on the worker thread. |
| **FR-LLM-03** | The LLM Client shall send the text to the OpenAI Chat Completions API with a Ukrainian-language system prompt and configurable model. |
| **FR-LLM-04** | The LLM response text shall be delivered to the Audio Output for playback (future: via TTS synthesis). |
| **FR-LLM-05** | If the LLM Client is unavailable (no API key) or returns an error, the system shall play the error sound and log the failure. Core offline commands must remain functional. |
| **FR-LLM-06** | The LLM network request shall not block the STT stream or freeze the system tray UI. |

---

## 5. Tech Stack

### 5.1 Runtime Dependencies

| Library | Version Constraint | Purpose |
|---|---|---|
| `vosk` | `>=0.3.45` | Offline speech-to-text engine (Kaldi-based). |
| `sounddevice` | `>=0.4.6` | PortAudio binding for non-blocking audio capture. |
| `sentence-transformers` | `>=2.2.0` | Multilingual sentence embeddings for semantic matching. |
| `torch` | `>=2.0.0` (CPU build) | Tensor operations backend for sentence-transformers. |
| `pygame-ce` | `>=2.5.0` | Low-latency audio playback via `pygame.mixer` (community edition). |
| `pystray` | `>=0.19.5` | Windows system tray icon and menu. |
| `Pillow` | `>=10.0.0` | Image handling for tray icon (pystray dependency). |
| `openai` | `>=1.0.0` | OpenAI GPT API client for LLM fallback. |
| `keyboard` | `>=0.13.5` | Global OS-level hotkey capture for Push-to-Talk mode. |
| `PyYAML` | `>=6.0` | Configuration file parsing. |
| `colorama` | `>=0.4.6` | Colored console output for debug/development mode. |

### 5.2 Development Dependencies

| Library | Purpose |
|---|---|
| `pytest` | Unit and integration testing. |
| `pytest-mock` | Mocking for isolated module tests. |
| `ruff` | Linting and formatting. |

### 5.3 External Models (Not pip-installed)

| Asset | Source | Size | Notes |
|---|---|---|---|
| Vosk Ukrainian Model (small) | [alphacephei.com/vosk/models](https://alphacephei.com/vosk/models) | ~50 MB | Must be downloaded and extracted to `model_uk/`. |
| `paraphrase-multilingual-MiniLM-L12-v2` | Hugging Face Hub (auto-downloaded) | ~470 MB | Cached in `~/.cache/torch/sentence_transformers/`. |

### 5.4 System Dependencies

| Dependency | Notes |
|---|---|
| **PortAudio** | Bundled with the `sounddevice` wheel on Windows; no separate install needed. |
| **Working Microphone** | Required; the STT engine selects the system default input device. |

---

## 6. Data Flow & Sequence Diagrams

### 6.1 Primary Flow: Speech → Local Command (Tier 1 / Tier 2 Match)

```
 Microphone         STT Engine       Orchestrator       NLU Router       Cmd Executor     Audio Output
     │                  │                 │                  │                 │                │
     │  audio chunk     │                 │                  │                 │                │
     │─────────────────►│                 │                  │                 │                │
     │                  │ AcceptWaveform  │                  │                 │                │
     │                  │ (accumulate)    │                  │                 │                │
     │  audio chunk     │                 │                  │                 │                │
     │─────────────────►│                 │                  │                 │                │
     │                  │ phrase complete │                  │                 │                │
     │                  │────────────────►│                  │                 │                │
     │                  │                 │   route(text)    │                 │                │
     │                  │                 │─────────────────►│                 │                │
     │                  │                 │  (cmd_id, meta)  │                 │                │
     │                  │                 │◄─────────────────│                 │                │
     │                  │                 │                  │  execute(cmd)   │                │
     │                  │                 │──────────────────────────────────►│                │
     │                  │                 │                  │                 │  play(sound)   │
     │                  │                 │                  │                 │───────────────►│
     │                  │                 │                  │                 │                │
```

### 6.2 LLM Fallback Flow (No Local Match)

```
 STT Engine       Orchestrator       NLU Router       LLM Client       Audio Output
     │                 │                  │                 │                │
     │ phrase complete │                  │                 │                │
     │───────────────►│                  │                 │                │
     │                 │   route(text)    │                 │                │
     │                 │─────────────────►│                 │                │
     │                 │ (None,           │                 │                │
     │                 │  "llm_fallback") │                 │                │
     │                 │◄─────────────────│                 │                │
     │                 │                  │                 │  play(think)   │
     │                 │─────────────────────────────────────────────────►│
     │                 │   ask(text)      │                 │                │
     │                 │────────────────────────────────►│                │
     │                 │                  │  (network I/O)  │                │
     │                 │                  │  response text  │                │
     │                 │◄────────────────────────────────│                │
     │                 │                  │                 │  play(response)│
     │                 │─────────────────────────────────────────────────►│
     │                 │                  │                 │                │
```

> [!NOTE]
> During the entire `LLMClient.ask()` network call, the STT stream continues capturing audio on its own thread and the tray UI remains responsive on the main thread. Only the worker thread blocks on the network I/O.

### 6.3 Wake Word Flow

```
 STT Engine          Orchestrator
     │                    │
     │  "джарвіс"         │
     │───────────────────►│
     │                    │── Play activation sound
     │                    │── Set state = ACTIVE
     │                    │── Start timeout timer (10 s)
     │                    │
     │  "увімкни світло"  │
     │───────────────────►│
     │                    │── Route to NLU → execute
     │                    │── Reset timeout timer
     │                    │
     │  (silence 10 s)    │
     │                    │── Timeout fires
     │                    │── Set state = PASSIVE
     │                    │── Play deactivation sound (optional)
```

### 6.4 Push-to-Talk Flow

```
 Keyboard Hook       Orchestrator
     │                    │
     │  Ctrl+Alt+Space    │
     │──────────────────►│
     │                    │── Play activation sound
     │                    │── Set state = ACTIVE
     │                    │── Start timeout timer (10 s)
     │                    │
     │                    │◄── STT phrase arrives
     │                    │── Route to NLU → execute / LLM fallback
     │                    │── Reset timeout timer
     │                    │
     │                    │── Timeout fires → Set state = PASSIVE
```

---

## 7. Error Handling Strategy

### 7.1 Error Classification

| Category | Severity | Examples |
|---|---|---|
| **Fatal** | Critical — application must exit | Vosk model directory missing; microphone device unavailable; transformer model download failure. |
| **Recoverable** | Warning — operation skipped, system continues | Individual command handler exception; audio file not found; single STT frame decode error. |
| **Informational** | Info — logged only | Unrecognized utterance; low similarity score; empty transcription result. |

### 7.2 Per-Module Error Handling

#### STT Engine

| Error Scenario | Handling |
|---|---|
| Vosk model path does not exist or is corrupt | Raise `FatalStartupError` during bootstrap; Orchestrator catches and exits with user-facing message. |
| No microphone / `sounddevice.PortAudioError` | Raise `FatalStartupError`. |
| Audio callback receives a non-zero `status` | Log as warning; do **not** interrupt the stream. |
| `KaldiRecognizer` returns empty text | Silently discard; do not propagate to NLU. |

#### NLU Router

| Error Scenario | Handling |
|---|---|
| Transformer model fails to load (disk/network) | Raise `FatalStartupError`. |
| Encoding throws an unexpected exception | Catch, log as error, return `(None, "llm_fallback")`. |
| No match found (score below threshold) | Return `(None, "llm_fallback")` — this is normal flow, not an error. The Orchestrator decides whether to invoke the LLM Client. |

#### Command Executor

| Error Scenario | Handling |
|---|---|
| Plugin module has syntax/import errors | Log error at startup; skip the module; continue loading other plugins. |
| Handler raises an uncaught exception at runtime | Catch in executor; log full traceback; play error sound; do **not** crash. |
| `command_id` has no registered handler | Log warning; play error sound. |

#### Audio Output

| Error Scenario | Handling |
|---|---|
| `pygame.mixer.init()` fails | Log error; set audio subsystem to a no-op stub (silent mode). The application must still function without audio. |
| Requested WAV file does not exist | Log warning; skip playback. |

#### System Tray UI

| Error Scenario | Handling |
|---|---|
| Icon image file not found | Fall back to a programmatically generated solid-color icon. |
| `pystray` fails to create tray icon (e.g., headless environment) | Log error; continue running in console-only mode. |

#### LLM Client

| Error Scenario | Handling |
|---|---|
| API key not configured | `is_available` returns `False`; `ask()` returns a fallback string. System operates in offline-only mode. |
| Network timeout / connection error | Catch `openai.APITimeoutError` / `openai.APIConnectionError`; log warning; return user-friendly error string; play error sound. |
| Rate limit / quota exceeded | Catch `openai.RateLimitError`; log warning; return rate-limit message. |
| Unexpected API error | Catch `openai.APIError`; log full details; return generic error string. |

### 7.3 Logging Strategy

| Aspect | Detail |
|---|---|
| **Library** | Python standard `logging` module. |
| **Log Levels** | `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL` — standard Python levels. |
| **Console Handler** | Always active; level controlled by config (default: `INFO`). Uses `colorama` for colored output. |
| **File Handler** | Writes to `logs/jarvis.log` using `FileHandler` with `filemode='w'` — the log file is **overwritten on every startup** for simplicity. No rotation. |
| **Format** | `%(asctime)s [%(levelname)s] %(name)s: %(message)s` |
| **Module Loggers** | Each module creates its own logger via `logging.getLogger(__name__)`. |

### 7.4 Graceful Shutdown

The Orchestrator shall handle `SIGINT` / `SIGTERM` (and the tray "Quit" action) via a shutdown sequence:

1. Set a `threading.Event` (`shutdown_event`) to signal all loops.
2. Stop the Hotkey Listener (unregisters the global hook).
3. Stop the STT Engine (closes the audio stream, joins the recognition thread).
4. Shut down the LLM Client (cancel any pending requests).
5. Shut down the Audio Output (stop playback, quit mixer).
6. Destroy the Tray Icon.
7. Flush and close all log handlers.
8. Exit with code `0`.

Any exception during shutdown is logged but suppressed — the goal is to exit cleanly.

---

## 8. Non-Functional Requirements

### 8.1 Performance

| Metric | Target |
|---|---|
| **Cold start time** | < 15 s (dominated by transformer model load). |
| **STT latency** (audio block → text) | < 500 ms per block. |
| **NLU routing latency** (text → command_id) | < 100 ms (Tier 1) / < 300 ms (Tier 2). |
| **Audio playback start** | < 50 ms from `play()` call. |
| **Idle RAM usage** (after startup) | < 1.5 GB (transformer model is the primary consumer). |
| **Idle CPU usage** | < 5% on a modern quad-core. |

### 8.2 Reliability

| Requirement | Description |
|---|---|
| **Continuous Operation** | The system shall run indefinitely without memory leaks or resource exhaustion. |
| **Crash Isolation** | A failure in any single command plugin shall not bring down the application. |
| **Restart Recovery** | No persistent state is required; a clean restart fully restores functionality. |

### 8.3 Security

| Requirement | Description |
|---|---|
| **No Raw Audio Exfiltration** | Raw audio data shall never leave the local machine. Only recognized **text** may be sent to the LLM API when the user explicitly triggers a query (via wake word or PTT). |
| **API Key Security** | The OpenAI API key shall be stored in `config.yaml` or an environment variable. It shall never be logged or included in error messages. |
| **Plugin Sandboxing (future)** | Command plugins run in-process with full trust; future versions may introduce restricted execution contexts. |

### 8.4 Maintainability

| Requirement | Description |
|---|---|
| **Type Hints** | All public interfaces shall use Python type annotations. |
| **Docstrings** | All public classes and methods shall have docstrings following Google style. |
| **Linting** | Code shall pass `ruff` with the default rule set. |
| **Test Coverage** | Core modules (NLU Router, Command Executor) shall have ≥ 80% unit test coverage. |

---

## 9. Configuration Management

### 9.1 Configuration File (`config.yaml`)

```yaml
# Jarvis Configuration

# --- Activation ---
activation:
  mode: "wake_word"       # Options: "wake_word" | "ptt"
  timeout_seconds: 10

wake_word:
  phrase: "джарвіс"

ptt:
  hotkey: "ctrl+alt+space"

# --- Speech-to-Text ---
stt:
  model_path: "model_uk"
  sample_rate: 16000
  block_size: 8000

# --- NLU ---
nlu:
  embedding_model: "paraphrase-multilingual-MiniLM-L12-v2"
  similarity_threshold: 0.55

# --- LLM Fallback ---
llm:
  enabled: true
  api_key: ""              # or set OPENAI_API_KEY env var
  model: "gpt-3.5-turbo"
  system_prompt: "Ти — розумний асистент. Відповідай коротко і українською."
  timeout_seconds: 15

# --- Audio Output ---
audio:
  mixer_frequency: 44100
  mixer_buffer: 512
  sounds_dir: "assets/sounds"

# --- UI ---
ui:
  icon_path: "assets/icon.png"
  show_console: true

# --- Logging (simple) ---
logging:
  console_level: "INFO"
  file_level: "DEBUG"
  log_file: "logs/jarvis.log"   # overwritten on each startup

# --- Commands ---
commands:
  registry:
    "увімкни світло": "light_on"
    "люмус": "light_on"
    "вимкни світло": "light_off"
    "нокс": "light_off"
    "відкрий браузер": "browser_open"
    "гугл": "browser_open"
```

### 9.2 Configuration Loading Priority

1. **Default values** hard-coded in each module.
2. **`config.yaml`** overrides defaults.
3. **Environment variables** (prefixed `JARVIS_`) override config.yaml (future consideration).
4. **Command-line arguments** override everything (future consideration).

---

## 10. Glossary

| Term | Definition |
|---|---|
| **STT** | Speech-to-Text — the process of converting spoken audio into written text. |
| **NLU** | Natural Language Understanding — interpreting the meaning/intent of text. |
| **LLM** | Large Language Model — a cloud-based AI model (e.g., OpenAI GPT) used as an intelligent fallback for unrecognized queries. |
| **PTT** | Push-to-Talk — an activation mode where the user presses a global hotkey to begin speaking. |
| **Cosine Similarity** | A metric measuring the cosine of the angle between two vectors; ranges from -1 to 1, where 1 means identical direction. |
| **Embedding** | A dense numerical vector representation of text produced by a neural network. |
| **command_id** | A unique string identifier for an executable action (e.g., `"light_on"`, `"browser_open"`). |
| **Command Registry** | The mapping of Ukrainian phrases to `command_id` values. |
| **Vosk** | An open-source offline speech recognition toolkit based on Kaldi. |
| **PortAudio** | A cross-platform audio I/O library; used by `sounddevice` under the hood. |
| **Wake Word** | A specific phrase that activates the assistant from passive listening mode. |
| **Orchestrator** | The central module that owns all subsystems and coordinates the application lifecycle. |
| **Worker Thread** | The dedicated background thread ("brain") that runs the NLU routing, command execution, and LLM fallback loop. |
| **Plugin** | A self-contained Python module exposing command handlers via a standard interface. |

---

*End of Specification*
