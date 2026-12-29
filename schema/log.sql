-- One job's private log (tools/runlog.py): a small database per job in local/logs/, copied to the private folder's logs/.
-- tools/records.py reads the runs, steps and numbers of every job into db/records.sqlite, which checks the keys. Here nothing does: a log must never refuse a line.

-- Every toolkit command. A row is there from the start: no "exit" means it was cut off (or still runs).
CREATE TABLE "run" (
  "id" TEXT PRIMARY KEY,
  "at" REAL NOT NULL,          -- when it began, seconds since 1970
  "s" REAL NOT NULL,           -- seconds it took; for one cut off, as far as it is known
  "tool" TEXT NOT NULL,
  "args" TEXT,
  "exit" INTEGER,
  "v" TEXT,                    -- the toolkit's commit
  "crash" TEXT,                -- the error it didn't handle
  "said" TEXT,                 -- why it refused
  "parent" TEXT REFERENCES run(id),   -- the run that started it
  "cpu" REAL,                  -- seconds of processor time, its threads together
  "child_cpu" REAL,            -- the same of the programs it started and waited for
  "loading" REAL,              -- processor seconds before its work began: Python and its imports
  "metrics_ms" REAL            -- what saving these measurements cost
);

-- What a run did, by function or named step. Seconds of steps side by side (threads) add up to more than the run's.
CREATE TABLE "step" (
  "run" TEXT NOT NULL REFERENCES run(id),
  "worker" INTEGER NOT NULL,   -- 0: the command itself; else the number of a worker process
  "name" TEXT NOT NULL,        -- module.function, "module.function > step", or "web <host>", "program <name>"
  "called_by" TEXT,            -- the step it was first called from
  "calls" INTEGER NOT NULL,
  "s" REAL NOT NULL,           -- seconds in it, with what it called
  "own_s" REAL NOT NULL,       -- seconds in it alone
  "slowest_s" REAL NOT NULL,   -- its slowest call
  "failed" INTEGER NOT NULL,   -- calls that ended in an error, also one that was caught later
  "error" TEXT,                -- the last of them
  "running" INTEGER NOT NULL,  -- calls that had not ended: where a run that was cut off stood
  "partly" INTEGER NOT NULL,   -- 1: tiny and called so often that measuring stopped; later time counts for its caller
  "code" TEXT,                 -- changes when the function's code does
  PRIMARY KEY ("run", "worker", "name")
);

-- What a tool says about its own work: work done, retries, and how good the result is.
CREATE TABLE "number" (
  "run" TEXT NOT NULL REFERENCES run(id),
  "worker" INTEGER NOT NULL,
  "step" TEXT NOT NULL,        -- the step it was said in
  "kind" TEXT NOT NULL,        -- work, retry or quality
  "name" TEXT NOT NULL,
  "value" REAL NOT NULL,       -- work and retry: the sum; quality: the last one said
  PRIMARY KEY ("run", "worker", "step", "kind", "name")
);

-- What the watcher (tools/job_watch.py) saw of the job's tool calls, each thing once. No row at all: this job's calls weren't watched.
CREATE TABLE IF NOT EXISTS "seen" (
  "what" TEXT NOT NULL,        -- web: a page or search; archive: a refused look at archived craft files; watching: the watcher runs
  "name" TEXT NOT NULL,        -- the host, "web search" or "an open page"; for archive the tool that tried
  "at" REAL NOT NULL,
  PRIMARY KEY ("what", "name")
);

-- What one Pob process measured with one loadout. "body" is the whole row as packed JSON, with the changes it tried.
CREATE TABLE "pob" (
  "id" TEXT PRIMARY KEY,
  "at" REAL NOT NULL,
  "s" REAL NOT NULL,
  "script" TEXT,
  "toolkit" INTEGER,
  "file" TEXT,
  "loadout" TEXT,
  "skill" TEXT,
  "ascendancy" TEXT,
  "evals" INTEGER,
  "dps" REAL,                  -- the most any change gave, or the build as loaded
  "body" BLOB NOT NULL
);
