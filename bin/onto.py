"""
create ontology from pipe seperated values file
"""

# pylint: disable=global-variable-undefined
# pylint: disable=invalid-name
# pylint: disable=pointless-string-statement

from pprint import pprint as pp
import csv
import inspect
import logging
import os
import yaml

from owlready2 import get_ontology, types, Thing, FunctionalProperty



# ----------------------------------------------------------------------------

CONFIG_FILE = "etc/config.yaml"

# ----------------------------------------------------------------------------

# dummy definitions for pylint
APP_ROOTDIR = None
ONTO_NAME = None
ONTO_DOMAIN = None

# ----------------------------------------------------------------------------



def import_config():
    """ import static config from CONFIG_FILE (config.yaml) """

    logging.basicConfig(level=logging.INFO)
    logging.info(" * %s():", inspect.currentframe().f_code.co_name)

    with open(CONFIG_FILE, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    globals().update(cfg)

    global ONTO_CONFIGDIR
    global ONTO_ROOTDIR
    global EXPORT_ROOTDIR
    global METADATA_ROOTDIR
    global PSV_FILE
    global OWL_FILE

    ONTO_CONFIGDIR = APP_ROOTDIR + "etc/" + ONTO_NAME + "/"
    ONTO_ROOTDIR = APP_ROOTDIR + "var/" + ONTO_NAME + "/data/"
    EXPORT_ROOTDIR = APP_ROOTDIR + "var/" + ONTO_NAME + "/exports/"
    METADATA_ROOTDIR = APP_ROOTDIR + "var/" + ONTO_NAME + "/metadata/"
    PSV_FILE = ONTO_CONFIGDIR + ONTO_NAME + ".psv"
    OWL_FILE = METADATA_ROOTDIR + ONTO_NAME + ".owl"



def save_onto_to_owl_file(onto):
    """
    save ontology in rdf/xml format
    """

    logging.basicConfig(level=logging.INFO)
    logging.info(" * %s():", inspect.currentframe().f_code.co_name)

    pp(METADATA_ROOTDIR)
    os.makedirs(METADATA_ROOTDIR, exist_ok=True)
    pp(OWL_FILE)
    onto.save(file=OWL_FILE, format="rdfxml")



def onto_init(csv_path: str):
    """ 
    creates the ontology in python and 
    a filesystem representation for the ontology contents 
    """

    logging.basicConfig(level=logging.INFO)
    logging.info(" * %s():", inspect.currentframe().f_code.co_name)

    import_config()

    # create ontology
    # - The URI is just to have a unique name for it.
    # - It does not need to actually exist.
    global onto
    # TODO: Why use http? It will read from file:// aswell, right?
    onto = get_ontology("http://" + ONTO_DOMAIN + "/" + ONTO_NAME + "/" + ONTO_NAME + ".owl")

    with onto:
        class Document(Thing):
            """ representation of a document, an instance of the class """

            # TODO: create subclasses of Document for the three known node types:
            # section, file, link

            # initalization
            def __init__(self, value=None):
                """ initialize with whatever """
                self._value = value
                self.nodetype = None
                self.sectionname = None
                self.filename = None
                self.atime = None
                self.ctime = None
                self.mtime = None
                self.md5 = None
                self.linktarget = None

            # pylint: disable=missing-function-docstring
            # pylint: disable=multiple-statements
            # pylint: disable=invalid-name

            # setter methods:
            """ set instance properties """
            def set_nodetype(self, value: str):    self.nodetype = value

            #   - setter for nodetype == section (or subsection)
            def set_sectionname(self, value: str): self.sectionname = value

            #   - setter for nodetype == file
            def set_filename(self, value: str):    self.filename = value
            def set_atime(self, value: str):       self.atime = value
            def set_ctime(self, value: str):       self.ctime = value
            def set_mtime(self, value: str):       self.mtime = value
            def set_md5(self, value: str):
                self.md5 = value
                # this should not be accessibe from public

            #   - setter for nodetype == link
            def set_linktarget(self, value: str):  self.linktarget = value

            # getter methods:
            """ get instance properties """
            def get_nodetype(self):
                return self.nodetype if hasattr(self, "nodetype") else None

            #   - getter for nodetype == section (or subsection)
            def get_sectionname(self):
                return self.sectionname if hasattr(self, "sectionname") else None

            #   - getter for nodetype == file
            def get_filename(self):
                return self.filename if hasattr(self, "filename") else None

            def get_atime(self):
                return self.atime if hasattr(self, "atime") else None

            def get_ctime(self):
                return self.ctime if hasattr(self, "ctime") else None

            def get_mtime(self):
                return self.mtime if hasattr(self, "mtime") else None

            def get_md5(self):
                return self.md5 if hasattr(self, "md5") else None

            #   - getter for nodetype == link
            def get_linktarget(self):
                return self.linktarget if hasattr(self, "linktarget") else None

        logging.info("     - Document Class IRI: %s", Document.iri)
        logging.info("     - Document Class Name: %s", Document.name)

        # child classes of Document:
        """ definition of properties as subclasses of the document class """
        class nodetype(Document >> str, FunctionalProperty):
            """ Document identifies as this type of node: [section, file, link] """

        #   - properties for nodetype == section (or subsection)
        class sectionname(Document >> str, FunctionalProperty):
            """
            Document instance is a section of the parent Document
            (Analogie: Karteireiter innerhalb des Ordners)
            """

        #   - properties for nodetype == file
        class filename(Document >> str, FunctionalProperty):
            """ Document instance points to a file on disk """

        class atime(Document >> str, FunctionalProperty):
            """ Document file's access timestamp """

        class ctime(Document >> str, FunctionalProperty):
            """ Document file's change timestamp """

        class mtime(Document >> str, FunctionalProperty):
            """ Document file's modification timestamp """

        class md5(Document >> str, FunctionalProperty):
            """ Document file's MD5 hash checksum """

        #   - properties for nodetype == link
        class linktarget(Document >> str, FunctionalProperty):
            """ Document link's target URI or ontology tree target node """
            """ - Sections can be referenced as anchor tags of """
            """   an absolute or relative URI """



        with open(csv_path, newline='', encoding="utf-8") as csvfile:
            rows = csv.DictReader(
              filter(
                lambda row: row.strip() and not row.startswith("#"), csvfile
              ), delimiter='|')

            global class_map
            class_map = {}
            node_count = 0
            directory_count = 0

            for row in rows:
                trimmed_row = {
                  key.strip(): value.strip() if isinstance(value, str)
                    else value for key, value in row.items()
                }
                owner = trimmed_row["owner"].strip()
                superkey = trimmed_row["superkey"].strip()
                key = trimmed_row["key"].strip()
                fullname = trimmed_row["fullname"].strip()

                # fill parent_node with superkey
                if superkey and superkey in class_map:
                    parent_node = class_map[superkey]
                else:
                    parent_node = Document

                # create class dynamically from row
                new_class = types.new_class(key, (parent_node,))
                new_class.label = [fullname]
                # XXX key alleine ist kein Primärschlüssel!
                class_map[key] = new_class
                node_count = node_count + 1

                # create directory
                owner_dir = os.path.join(ONTO_ROOTDIR, owner)
                superkey_dir = os.path.join(owner_dir, superkey)
                key_dir = os.path.join(superkey_dir, key)

                # pylint: disable=multiple-statements
                try: os.makedirs(owner_dir, exist_ok=False) ; directory_count += 1
                except FileExistsError: pass
                try: os.makedirs(superkey_dir, exist_ok=False) ; directory_count += 1
                except FileExistsError: pass
                try: os.makedirs(key_dir, exist_ok=False) ; directory_count += 1
                except FileExistsError: pass

                # create README.md
                fullname_file = os.path.join(key_dir, "README.md")
                if not os.path.exists(fullname_file):
                    with open(fullname_file, "w", encoding="utf-8") as f:
                        f.write(f"{fullname}\n")

        logging.info("     - created %s ontology nodes", str(node_count))
        logging.info("     - created %s directories", str(directory_count))

        pp(class_map)

    save_onto_to_owl_file(onto)


# ----------------------------------------------------------------------------

def onto_import():
    """
    imports new documents into existing ontology tree
    """

    import_config()

    def import_sectionlist():
        pass

    def import_linklist():
        pass

    def import_filelist():
        pass



    # ACHTUNG: onto_import ist ein EIGENSTÄNDIGER Aufruf,
    # die class_map vom init ist weg!
    # deshalb muss die class_map zuerst neu aufgebaut werden!

#   doc = class_map["AV"]("Anstellungsvertrag")
#   doc.set_filename("test.pdf")

#   pp(doc)
#   pp(doc.get_filename())

#   # Query: Alle Dokumente der Kategorie Steuer (superclass)
#   print("Instanzen von A7:")
#   if "A7" in class_map:
#       for inst in class_map["A7"].instances():
#           print("-", inst)

    save_onto_to_owl_file(onto)

# ----------------------------------------------------------------------------



if __name__ == "__main__":
    print("This module should never be called directly. Please use odms.")



#   # Query: Alle Dokumente der Kategorie Steuer (superclass)
#   print("Instanzen von A7:")
#   if "A7" in class_map:
#       for inst in class_map["A7"].instances():
#           print("-", inst)

