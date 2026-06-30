"""
odms.py is the control script for the
ontology document management system odms
"""

import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))
from pathsanitize import sanitize_path_component  # noqa: E402

# ----------------------------------------------------------------------------


def onto_init_command(args):
  """Load ontology configuration and initialize the ontology tree."""

  from onto import import_config, onto_init

  import_config()
  onto_init(args.file)


def web_start_command(args):
  """Start the web frontend."""

  from web import web_start

  web_start(args)


def store_add_document_command(args):
  """Store a document in a category folder."""

  from store import add_document_to_category

  add_document_to_category(
    owner=sanitize_path_component(args.owner),
    superkey=sanitize_path_component(args.superkey),
    key=sanitize_path_component(args.key),
    source=args.source,
    name=args.name,
  )


def store_add_category_command(args):
  """Create a category and persist it into ontology PSV."""

  from store import add_category

  add_category(
    owner=sanitize_path_component(args.owner),
    superkey=sanitize_path_component(args.superkey),
    key=sanitize_path_component(args.key),
    fullname=args.fullname,
  )


def store_delete_category_command(args):
  """Delete an empty category from PSV and filesystem."""

  from store import delete_category

  delete_category(
    owner=sanitize_path_component(args.owner),
    superkey=sanitize_path_component(args.superkey),
    key=sanitize_path_component(args.key),
  )


def call_component_action():
    """
    parses the commandline options and
    calls an action function for the component
    """

    parser = argparse.ArgumentParser(
        prog="odms.py",
        description="Command line interface for the ontology document " +
          " management system odms"
    )
    subparsers = parser.add_subparsers(dest="component", required=True)

    # component "onto"
    onto_parser = subparsers.add_parser("onto", help="work on ontologies")
    onto_sub = onto_parser.add_subparsers(dest="action", required=True)

    # component "onto", action "init"
    onto_add_parser = onto_sub.add_parser("init", help="initialize new " +
      "ontology")
    onto_add_parser.add_argument("-f", "--file", required=True,
      help="pipe-seperated-value file")
    onto_add_parser.set_defaults(func=onto_init_command)

    # component "onto", action "empty"
    # component "onto", action "destroy"
    # component "onto", action "rename"
    # component "onto", action "chroot"
    # component "onto", action "import"
    # component "onto", action "export"
    # component "onto", action "list"

    # component "web"
    web_parser = subparsers.add_parser("web", help="control web frontend")
    web_sub = web_parser.add_subparsers(dest="action", required=True)

    # component "web", action "start"
    web_add_parser = web_sub.add_parser("start", help="start web frontend")
    web_add_parser.add_argument("--host", default="127.0.0.1",
      help="bind host for the web server")
    web_add_parser.add_argument("--port", type=int, default=8000,
      help="bind port for the web server")
    web_add_parser.add_argument("-F", "--foreground", action="store_true",
      help="kept for compatibility; server currently runs in foreground")
    web_add_parser.set_defaults(func=web_start_command)

    # component "web", action "stop"
    # component "web", action "logs"

    # component "store"
    store_parser = subparsers.add_parser("store", help="manage stored documents")
    store_sub = store_parser.add_subparsers(dest="action", required=True)

    # component "store", action "add-document"
    store_add_parser = store_sub.add_parser("add-document",
      help="copy a document into a category folder")
    store_add_parser.add_argument("--owner", required=True,
      help="owner key for the category")
    store_add_parser.add_argument("--superkey", default="",
      help="parent category key")
    store_add_parser.add_argument("--key", required=True,
      help="target category key")
    store_add_parser.add_argument("--source", required=True,
      help="source file path to import")
    store_add_parser.add_argument("--name", required=False,
      help="optional target file name")
    store_add_parser.set_defaults(func=store_add_document_command)

    # component "store", action "add-category"
    store_add_category_parser = store_sub.add_parser("add-category",
      help="create a new category and update ontology psv")
    store_add_category_parser.add_argument("--owner", required=True,
      help="owner key for the category")
    store_add_category_parser.add_argument("--superkey", default="",
      help="parent category key")
    store_add_category_parser.add_argument("--key", required=True,
      help="new category key")
    store_add_category_parser.add_argument("--fullname", required=True,
      help="human readable category name")
    store_add_category_parser.set_defaults(func=store_add_category_command)

    # component "store", action "delete-category"
    store_del_category_parser = store_sub.add_parser("delete-category",
      help="delete an empty category from PSV and filesystem")
    store_del_category_parser.add_argument("--owner", required=True,
      help="owner key for the category")
    store_del_category_parser.add_argument("--superkey", default="",
      help="parent category key")
    store_del_category_parser.add_argument("--key", required=True,
      help="category key to delete")
    store_del_category_parser.set_defaults(func=store_delete_category_command)



    # ------------------------------------------------------------------------

    args = parser.parse_args()
    args.func(args)

#   #pp(args)
#   if args.component == "onto":
#       if args.action == "init":
#           pp(f"onto/init: {args.file}")
#       elif args.action == "destroy":
#           pp(f"onto/destroy: {args.ontoname}")
#   elif args.component == "web":
#       if args.action == "start":
#           pp("web/start")
#       elif args.action == "stop":
#           pp("web/stop")

# ----------------------------------------------------------------------------

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    logging.info(" %s", __file__ )

    call_component_action()
