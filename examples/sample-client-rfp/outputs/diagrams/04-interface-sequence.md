# Interface Sequence Flow

```mermaid
sequenceDiagram
    participant Client
    participant Platform
    participant Integration
    participant External
    Client->>Platform: Request
    Platform->>Integration: Orchestrate call
    Integration->>External: Invoke interface
    External-->>Integration: Response
    Integration-->>Platform: Normalized payload
    Platform-->>Client: Outcome
```

Notes:
- Plain text labels only.
- Refine technical detail in Phase 5.
