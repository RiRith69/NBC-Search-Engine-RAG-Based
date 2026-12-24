# 08 · Code map

| To review | Start here |
| --- | --- |
| App creation and allowed origins | [main.py](../backend/app/main.py) and [config.py](../backend/app/core/config.py) |
| Endpoints and validation | [routes.py](../backend/app/api/routes.py) and [schemas.py](../backend/app/schemas.py) |
| Notebook scoring | [bm25.py](../backend/app/services/bm25.py) |
| Collection selection and original hybrid hook | [retrieval.py](../backend/app/services/retrieval.py) |
| Database control | [connection.py](../backend/app/database/connection.py) and [inspect.py](../backend/app/database/inspect.py) |
| Frontend fetch and types | [api.ts](../frontend/lib/api.ts) |
| Thread order, loading and retry | [workspace.tsx](../frontend/components/workspace.tsx) |
| Navigation and search field | [sidebar.tsx](../frontend/components/sidebar.tsx) and [composer.tsx](../frontend/components/composer.tsx) |
| Examples, answers and direct citations | [welcome.tsx](../frontend/components/welcome.tsx) and [results.tsx](../frontend/components/results.tsx) |
| Layout and colors | [globals.css](../frontend/app/globals.css) |

Keep internal database fields out of the public schema. Treat new metadata as optional and test a case where it is absent. Keep retrieval and citation formatting separate. The frontend never receives vectors or issues SQL.

The launch commands bind to the local machine. This build has no accounts or network access controls for shared deployment. Do not expose a private corpus on a public network.
