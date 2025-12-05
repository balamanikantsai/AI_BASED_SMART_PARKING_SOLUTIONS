# Architecture Diagram — Intelligent Parking Intrusion Detection

Below is a clean, shareable architecture diagram (Mermaid) and supporting notes you can paste into Banana Gemini or any renderer that supports Mermaid/Markdown to generate a visual diagram.

---

## Mermaid Diagram

```mermaid
flowchart TD
  subgraph Video_Ingest
    A[Camera(s) / Video Files]
  end

  subgraph Perception[Perception Layer]
    B[YOLOv8n Detector]\n(object detection: person, car)
    C[Proximity Filter]\n(center-to-center, 15% diag)
  end

  subgraph Authorization[Authorization Layer]
    D[Parking Slot Mapper]\n(map car bbox -> slot_id using trapezium coords)
    E[SQLite Whitelist DB]\n(parking_slot, sessions, people_info)
    F[Face Embedding (DeepFace)]\n(128-dim Facenet + RetinaFace)
    G[Face Matcher]\n(cosine similarity, threshold 0.60)
  end

  subgraph Semantic[Semantic Reasoning Layer]
    H[VLM Depth Analysis]\n(Gemini-2.5-flash by default)
    I[VLM Behavior Analysis]\n(behavior classification: none/low/med/high)
  end

  subgraph Coordination[Coordination & Storage]
    J[Ignore List]\n(temporal consolidation, similarity >= 0.80)
    K[Results Store]\n(JSON + marked images)
    L[Thread Pool]\n(threading + locks)
  end

  A --> B
  B --> C
  C -->|proximate pairs| D
  D --> E
  C --> F
  F --> G
  G -->|authorized| K
  G -->|unauthorized| H
  H -->|if_close| I
  I --> K
  I --> J
  J --> C
  L --> F
  L --> H
  L --> I
  K -->|reports| M[Operator / Dashboard]
```

---

## Diagram Notes (Concise)

- Video sources (live cameras or recorded files) are fed into YOLOv8n for person/car detection.
- The Proximity Filter uses a normalized distance threshold (PROXIMITY_THRESHOLD = 0.15 of diagonal) to create person-car candidate pairs.
- Parking Slot Mapper converts car bbox center into slot_id using stored trapezium coordinates (DB or JSON). This allows session lookup.
- Face Embedding uses DeepFace (Facenet + RetinaFace). Embeddings are 128-D vectors.
- Face Matcher computes cosine similarity. Authorization threshold: 0.60.
- For unauthorized pairs: run VLM Depth Analysis first (cheap semantic check) -> if close, run VLM Behavior Analysis for threat classification.
- Ignore List: stores embeddings per slot to avoid re-analyzing the same person (IGNORE_SIMILARITY_THRESHOLD = 0.80).
- Threading: work is parallelized. Use locks around DeepFace and shared structures (DB reads/writes, ignore lists).
- Outputs: `vlm_analysis_output/vlm_analysis_results.json` + marked images for audit and reporting.

---

## Deployment / Config Tips

- The implementation uses Gemini `gemini-2.5-flash` by default, called via REST (`GEMINI_API_URL`). The API key is set via `.env`.
- You can replace the VLM with another provider. Change the `GEMINI_API_URL` and adapt payload parsing. Recommended alternatives: OpenAI (GPT-4o-mini + vision), Anthropic Claude, Llama-3, Banana-hosted Gemini.
- Rate-limit and cost control: `GEMINI_API_DELAY`, `MAX_VLM_CALLS`.
- Performance: pre-load DeepFace models to avoid first-call latency and use a `deepface_lock` to prevent multithreaded crashes.

---

## Example Banana Gemini Prompt (to render this diagram or create a stylized image)

Paste the Mermaid block above into Banana (or other renderer) and request a stylized diagram.

Prompt example:

"Create a clean, modern architecture diagram from the following Mermaid code. Use consistent colors: blue for perception, green for authorization, purple for semantic analysis, gray for coordination. Add concise labels for each box and directional arrows. Keep the layout horizontal and include a small legend for thresholds (proximity 0.15, face-match 0.60, ignore 0.80)." 

Then paste the Mermaid code block.

---

## Quick Reference: Configuration Constants

- PROXIMITY_THRESHOLD = 0.15
- SIMILARITY_THRESHOLD = 0.60
- IGNORE_SIMILARITY_THRESHOLD = 0.80
- GEMINI_API_DELAY = 2.0 (seconds)
- MAX_VLM_CALLS = 5

---

## Security & Privacy

- Store VLM keys in environment variables or secure vaults. Do not commit keys to version control.
- Consider obfuscating or redacting faces in shared images unless you have consent.

---

If you want, I can also generate a PNG/SVG version locally by rendering the Mermaid diagram or prepare a brief PNG for your slides. Tell me which format you prefer.