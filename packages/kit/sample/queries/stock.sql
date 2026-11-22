-- The stock of a shop: each thing it holds, how many and at what price.
-- Read by the import import-stock (design/data.yaml); its ? is the shop,
-- the import's argument shop=NAME (Market where none is given).
SELECT name, shop, count, price FROM stock WHERE shop = ? ORDER BY name
