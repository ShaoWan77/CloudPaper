# CloudPaper Architecture

CloudPaper is an Obsidian-like cloud paper note library for a cloud computing course project.

## Components

- Frontend: React + Vite, paper library, note viewer, concept library and graph page.
- Backend API: FastAPI, REST APIs for import, papers, concepts, graph and QA.
- Database: SQLite in the MVP; can be replaced by PostgreSQL.
- Storage: local file storage in the MVP; can be replaced by MinIO/S3.
- Worker model: implemented with FastAPI background tasks in the MVP; can be upgraded to Redis + Celery.

## Data Flow

1. User submits an arXiv URL or uploads a PDF.
2. Backend creates an import task.
3. The background task fetches metadata, downloads or reads PDF, extracts text and generates a structured note.
4. Concepts and paper-concept graph edges are persisted.
5. Frontend polls task status and opens the generated paper note.
6. QA API answers questions using the paper note, extracted text and related concepts.

## Cloud Computing Extension

For a fuller cloud-native design, split the background task into workers and use:

- Redis as message queue.
- PostgreSQL as metadata database.
- MinIO/S3 as object storage.
- Chroma/FAISS/pgvector as vector store.
- Kubernetes for horizontal scaling of paper workers.
