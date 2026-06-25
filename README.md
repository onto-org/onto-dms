# onto-dms

an ontology-based document management system, targeted to get the fucking 
taxes done more easily

## What is onto-dms?

onto-dms, or shorter odms collects information from paper documents and 
possibly other sources like e-mail and pictures aswell.

## Control it with a CLI tool

use this to create a new ontology:
$ python bin/odms.py onto init -f etc/ontology-minimal2/ontology-minimal2.psv

start web frontend:
$ python bin/odms.py web start --host 127.0.0.1 --port 8000

import a document into a category via CLI:
$ python bin/odms.py store add-document --owner JK --superkey A.* --key A7 --source C:/path/to/file.pdf

create a new category via CLI:
$ python bin/odms.py store add-category --owner JK --superkey A.* --key A9 --fullname "New category"

The web UI shows the ontology tree grouped by owner and category, then overlays
documents from the generated data folders and exposes file metadata such as
timestamps, size, MIME type, and relative storage path.

The web UI also supports selecting a category, choosing a local document, and
uploading it through the running web server. The server persists the upload by
calling the CLI storage command, then refreshes the tree. Each stored document
has a details page with metadata and an inline viewer for images, PDFs, and
text-like files.

The web UI additionally supports creating categories from owner or category
detail panels. New categories are persisted by invoking the CLI category
creation command and then reloading the ontology tree.

## User Story

As a user organizing documents,
I want to open a category in the web UI, select a local file, and add it to that category,
so that the document immediately appears in the ontology tree with its metadata and a dedicated details page for previewing or downloading it.



> Ontologien sind ja eigentlich auch nur Taxonomien mit Hierarchien.
