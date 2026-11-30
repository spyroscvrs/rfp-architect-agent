# Dependencies and Sequencing

```mermaid
flowchart TD
  Scope[Scope confirmation] --> Design[Target-state design]
  Design --> Integration[Interface alignment]
  Integration --> Build[Build and configuration]
  Build --> Cutover[Cutover readiness]
```
