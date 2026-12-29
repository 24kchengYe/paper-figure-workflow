"""In-memory Zotero fixtures. No live profiles or network."""
import sqlite3
import unittest
from contextlib import closing
from scripts import zotero_index as z


class ZoteroTests(unittest.TestCase):
    def test_hierarchy_search_is_distinct(self):
        folders = [dict(id=1, name="root", parent=None), dict(id=2, name="branch", parent=1)]
        x = dict(title="Cities", year="2020", venue="v", doi="", authors="Test",
                 tags=["mapping"], pdfs=["file:///example.pdf"], folders=[1, 2])
        data = dict(folders=folders, items=[x, dict(x, pdfs=[], folders=[2])])
        self.assertEqual(z.search(data, "cities MAPPING", "root", True), [x])
        self.assertEqual(len(z.search(data, folder="2")), 2)
        with self.assertRaises(ValueError):
            z.search(data, folder="unknown")

    def test_suspect_journal_only(self):
        self.assertTrue(z.suspect_title("*An Example*, 4", "An Example"))
        self.assertFalse(z.suspect_title("An Example of Urban Mapping", "An Example"))
        self.assertFalse(z.suspect_title("*Different*", "An Example"))

    def test_personal_live_items_only(self):
        with closing(sqlite3.connect(":memory:")) as db:
            db.executescript("""
            CREATE TABLE libraries(libraryID INTEGER,type TEXT);
            INSERT INTO libraries VALUES(1,'user'),(2,'feed'),(3,'group');
            CREATE TABLE items(itemID INTEGER,key TEXT,libraryID INTEGER,itemTypeID INTEGER);
            CREATE TABLE itemTypes(itemTypeID INTEGER,typeName TEXT);
            INSERT INTO itemTypes VALUES(1,'journalArticle'),(2,'note'),(3,'annotation');
            INSERT INTO items VALUES(1,'A',1,1),(2,'B',2,1),(3,'C',3,1),(4,'D',1,2),(5,'E',1,3),(6,'F',1,1);
            CREATE TABLE deletedItems(itemID INTEGER);
            INSERT INTO deletedItems VALUES(6);
            CREATE TABLE collections(collectionID INTEGER,parentCollectionID INTEGER,collectionName TEXT,libraryID INTEGER);
            INSERT INTO collections VALUES(1,NULL,'Active',1),(2,NULL,'Deleted',1);
            CREATE TABLE deletedCollections(collectionID INTEGER);
            INSERT INTO deletedCollections VALUES(2);
            CREATE TABLE collectionItems(itemID INTEGER,collectionID INTEGER);
            INSERT INTO collectionItems VALUES(1,1),(1,2);
            CREATE TABLE fields(fieldID INTEGER,fieldName TEXT);
            CREATE TABLE itemData(itemID INTEGER,fieldID INTEGER,valueID INTEGER);
            CREATE TABLE itemDataValues(valueID INTEGER,value TEXT);
            CREATE TABLE itemCreators(itemID INTEGER,creatorID INTEGER,orderIndex INTEGER);
            CREATE TABLE creators(creatorID INTEGER,firstName TEXT,lastName TEXT);
            CREATE TABLE tags(tagID INTEGER,name TEXT);
            CREATE TABLE itemTags(itemID INTEGER,tagID INTEGER);
            CREATE TABLE itemAttachments(itemID INTEGER,parentItemID INTEGER,path TEXT,contentType TEXT);
            """)
            folders, items, files = z.read_sql(db)
            self.assertEqual([f["id"] for f in folders], [1])
            self.assertEqual(list(items), [1])
            self.assertEqual(items[1]["folders"], [1])
            self.assertFalse(files)
            self.assertEqual(db.execute("PRAGMA query_only").fetchone()[0], 1)
