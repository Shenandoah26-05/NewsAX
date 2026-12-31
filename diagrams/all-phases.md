# Architecture diagrams

Yellow boxes are new in that phase.

## Phase 1: Basic flow

```mermaid
flowchart TD
    A[arXiv] --> F[Fetchers]
    B[Blog RSS] --> F
    F --> C[Clean and remove duplicates]
    C <--> S[(SQLite: seen list)]
    C --> R[Rank by similarity]
    P[/profile.yaml/] --> R
    E[Embedding model] --> R
    R --> O[/report.md/]
    class F,C,S,R,P,E,O new
    classDef new fill:#ffe08a,stroke:#b7791f,color:#000
```

## Phase 2: Pick and read well

```mermaid
flowchart TD
    A[Fetch and clean] --> B[Similarity rank, keep about 40]
    B --> C[LLM scoring]
    C -->|top 8| D[Fact extraction]
    D --> Q{Quote found in source?}
    Q -->|no| X[Drop fact]
    Q -->|yes| S[(SQLite: articles and facts)]
    S --> O[/report.md/]
    L[LLM layer: Ollama or OpenRouter] -.-> C
    L -.-> D
    class C,D,Q,X,L new
    classDef new fill:#ffe08a,stroke:#b7791f,color:#000
```

## Phase 3: Your reactions

```mermaid
flowchart TD
    A[Fetch] --> B[Rank]
    B --> C[Extract facts]
    C --> D[Synthesizer writes the report]
    D --> W[Web page: FastAPI and HTMX]
    W --> U([You])
    U -->|thumbs up, down, note| F[(SQLite: feedback)]
    class D,W,F new
    classDef new fill:#ffe08a,stroke:#b7791f,color:#000
```

## Phase 4: Learning

```mermaid
flowchart TD
    A[Fetch] --> B[Rank]
    B --> C[Extract facts]
    C --> D[Synthesize]
    D --> W[Web page]
    W --> U([You])
    U --> F[(Feedback)]
    F --> M[(Mem0: preferences)]
    F --> G[Update weights]
    G --> B
    M --> B
    M --> D
    C --> Q[(Qdrant: past facts)]
    Q -->|related past facts| D
    class M,G,Q new
    classDef new fill:#ffe08a,stroke:#b7791f,color:#000
```

## Phase 5: Daily use

```mermaid
flowchart TD
    T([Scheduler: every morning]) --> A
    subgraph LG[LangGraph run, resumes from last checkpoint]
        A[Fetch] --> B[Rank] --> C[Extract facts] --> D[Synthesize]
    end
    N[arXiv and blogs] --> A
    N2[Substack, OpenAlex, Reddit optional] --> A
    D --> W[Web page]
    W --> U([You])
    U --> F[(Feedback)]
    F --> M[(Memory: SQLite, Qdrant, Mem0)]
    M --> B
    M --> D
    F --> Y[Style guide tuning, with your approval]
    Y --> D
    class T,N2,Y new
    classDef new fill:#ffe08a,stroke:#b7791f,color:#000
```
