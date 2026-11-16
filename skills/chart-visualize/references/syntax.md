# Mermaid Patterns

Pick the first type that fits. Each pattern is minimal and renders as-is.

| Need | Type |
| --- | --- |
| Process, workflow, architecture, data flow | `flowchart` |
| API calls, request lifecycle between actors | `sequenceDiagram` |
| Lifecycle, status transitions | `stateDiagram-v2` |
| Database tables and relations | `erDiagram` |
| Classes, interfaces, domain model | `classDiagram` |
| Schedule, roadmap | `gantt` |
| Share of a whole | `pie` |
| Trend or comparison over x values | `xychart-beta` |
| Idea hierarchy | `mindmap` |
| Branching history | `gitGraph` |

## flowchart (architecture with groups)

```mermaid
flowchart LR
  user["User"] --> lb["Load balancer"]
  subgraph app["App tier"]
    api["Orders API"] --> worker["Worker"]
  end
  lb --> api
  api --> db[("PostgreSQL")]
  worker -. "publish" .-> mq[["Kafka"]]
```

Shapes: `["box"]`, `("rounded")`, `[("database")]`, `[["subroutine/queue"]]`, `{"decision"}`, `(("circle"))`. Direction: `TB` or `LR`.

## sequenceDiagram

```mermaid
sequenceDiagram
  autonumber
  participant C as Client
  participant A as API
  participant D as DB
  C->>A: POST /orders
  A->>D: insert order
  D-->>A: id
  alt invalid
    A-->>C: 400
  else ok
    A-->>C: 201 Created
  end
```

## stateDiagram-v2

```mermaid
stateDiagram-v2
  [*] --> Draft
  Draft --> Submitted: submit
  Submitted --> Approved: approve
  Submitted --> Draft: reject
  Approved --> [*]
```

## erDiagram

```mermaid
erDiagram
  CUSTOMER ||--o{ ORDER : places
  ORDER ||--|{ ORDER_ITEM : contains
  ORDER {
    bigint id PK
    bigint customer_id FK
    timestamp created_at
  }
```

## classDiagram

```mermaid
classDiagram
  class OrderService {
    +create(cmd) Order
  }
  OrderService --> OrderRepository
  OrderRepository <|.. JpaOrderRepository
```

## gantt

```mermaid
gantt
  dateFormat YYYY-MM-DD
  title Release plan
  section Build
  Backend :a1, 2026-11-02, 10d
  Frontend :after a1, 7d
```

## pie and xychart-beta

```mermaid
pie title Traffic by channel
  "Web" : 62
  "Mobile" : 33
  "API" : 5
```

```mermaid
xychart-beta
  title "Requests per month"
  x-axis [Jan, Feb, Mar, Apr]
  y-axis "Requests (k)" 0 --> 120
  bar [40, 65, 90, 110]
  line [40, 65, 90, 110]
```

## mindmap and gitGraph

```mermaid
mindmap
  root((Payments))
    Providers
      Card
      Wallet
    Risks
```

```mermaid
gitGraph
  commit
  branch feature
  commit
  checkout main
  merge feature
```

## Common Parse Errors

| Error hint | Fix |
| --- | --- |
| `Expecting 'SQE'... got 'PS'` | Parentheses in an unquoted label; quote the label |
| `Parse error ... 'end'` | Rename node `end` or quote it |
| Unexpected token near non-ASCII text | Quote the label |
| `No diagram type detected` | First line must be the diagram keyword |
