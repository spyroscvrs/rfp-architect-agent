# Interface Sequence

```mermaid
sequenceDiagram
  participant User
  participant Platform
  participant Core
  User->>Platform: Submit request
  Platform->>Core: Orchestrate processing
  Core-->>Platform: Return outcome
  Platform-->>User: Confirm response
```
