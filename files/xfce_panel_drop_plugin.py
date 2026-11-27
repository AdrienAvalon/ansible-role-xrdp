#!/usr/bin/env python3
"""Retire un greffon du gabarit de panneau XFCE (xfce4-panel.xml).

Usage : xfce_panel_drop_plugin.py <fichier> <type de greffon>

Supprime chaque propriété `plugin-N` du type donné (avec ses enfants) et
l'identifiant N des listes `plugin-ids` des panneaux. Affiche « changed »
si le fichier a été réécrit, « unchanged » sinon (fichier absent ou
greffon déjà retiré). Compatible Python 3.6 et suivants.
"""
import os
import sys
import xml.etree.ElementTree as ET


def main():
    if len(sys.argv) != 3:
        sys.stderr.write(__doc__)
        return 2
    path, plugin = sys.argv[1], sys.argv[2]
    if not os.path.exists(path):
        print("unchanged")
        return 0

    tree = ET.parse(path)
    removed_ids = set()
    for parent in tree.iter():
        for child in list(parent):
            name = child.get("name", "")
            if (child.tag == "property" and name.startswith("plugin-")
                    and child.get("value") == plugin):
                removed_ids.add(name[len("plugin-"):])
                parent.remove(child)
    if not removed_ids:
        print("unchanged")
        return 0

    for prop in tree.iter("property"):
        if prop.get("name") != "plugin-ids":
            continue
        for value in list(prop):
            if value.tag == "value" and value.get("value") in removed_ids:
                prop.remove(value)

    tmp = path + ".tmp"
    tree.write(tmp, encoding="UTF-8", xml_declaration=True)
    os.chmod(tmp, os.stat(path).st_mode & 0o7777)
    os.replace(tmp, path)
    print("changed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
