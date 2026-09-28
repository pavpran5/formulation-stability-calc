# import CSV and JSON
import csv
import time

# import INCI lookup and INCI to SMILES converter
from backend.inci_lookup import cache_lookup, inci_to_smiles

# set test limit for CSV lines
TEST_LIMIT = 10000

with open("backend/local_cache.csv") as f:
    reader = csv.DictReader(f)
    count = 0
    start = time.time()
    for row in reader:
        if count >= TEST_LIMIT:
            break
        name = row["inci_name"]
        if cache_lookup(name) is not None:
            continue
        result = inci_to_smiles(name)
        print(count, name, "->", result)
        time.sleep(0.25)
        count += 1

end = time.time()
print(f"Done. Processed {count} new names in {end - start:.1f} seconds.")