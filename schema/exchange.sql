-- The official currency exchange, hour by hour: what was traded for divine, chaos and exalted orbs. tools/exchange_store.py fills it.

-- The finished hours that were read, per league. An hour that isn't published yet has no row.
CREATE TABLE "exchange_hour" (
  "id" INTEGER PRIMARY KEY,
  "league" TEXT NOT NULL,
  "hour" INTEGER NOT NULL,            -- start of the hour, seconds since 1970 (UTC)
  UNIQUE ("league", "hour")
) STRICT;

-- One item against one orb in one hour. Paid over units is the hour's average price; low and high are its single best and worst trades.
CREATE TABLE "exchange_trade" (
  "hour_id" INTEGER NOT NULL REFERENCES "exchange_hour" ("id"),
  "item" TEXT NOT NULL,
  "paid_in" TEXT NOT NULL CHECK ("paid_in" IN ('Divine Orb', 'Chaos Orb', 'Exalted Orb')),
  "units" REAL NOT NULL CHECK ("units" > 0),
  "paid" REAL NOT NULL CHECK ("paid" > 0),
  "low" REAL,                         -- orbs for one item
  "high" REAL,
  "on_offer" INTEGER NOT NULL,        -- most of the item that stood for sale
  "orbs_on_offer" INTEGER NOT NULL,   -- most orbs that stood ready to buy it
  PRIMARY KEY ("hour_id", "item", "paid_in")
) STRICT, WITHOUT ROWID;
