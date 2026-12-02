import json
from pathlib import Path
import duckdb
import pandas as pd

nb=json.loads(Path('notebook/eda.ipynb').read_text(encoding='utf-8'))
for cell in nb['cells']:
    cell['source']=''.join(cell['source'])
for i,c in enumerate(nb['cells']):
    if c['cell_type']=='code':
        compile(c['source'],f'cell-{i}','exec')

c=duckdb.connect()
c.execute("SET TimeZone='UTC'")
c.execute("""CREATE TABLE fixture_submission_versions (
 submission_id BIGINT, version_id VARCHAR, problem_id VARCHAR, event_time TIMESTAMPTZ,
 observed_time TIMESTAMPTZ, verdict VARCHAR, participant_type VARCHAR, is_team BOOLEAN)""")
c.execute("""INSERT INTO fixture_submission_versions VALUES
 (1,'a','p','2025-01-01',NULL,'OK','CONTESTANT',FALSE),
 (1,'b','p','2025-01-01',NULL,'WRONG_ANSWER','CONTESTANT',FALSE),
 (2,'a','p','2025-01-01',NULL,'OK','PRACTICE',FALSE),
 (3,'a','q',NULL,NULL,'WRONG_ANSWER','PRACTICE',FALSE),
 (4,'a','q','2025-01-03',NULL,'OK','PRACTICE',FALSE),
 (5,'a','r','2025-01-04',NULL,'OK','VIRTUAL',TRUE),
 (6,'a',NULL,'2025-01-05',NULL,NULL,NULL,FALSE),
 (7,'a','z','2025-01-06',NULL,'OK','PRACTICE',FALSE),
 (8,'a','w','2025-01-07',NULL,'WRONG_ANSWER','PRACTICE',FALSE)
 """)
c.execute("""CREATE TABLE fixture_submission_observations (
 user_id VARCHAR, submission_id BIGINT,version_id VARCHAR,observed_time TIMESTAMPTZ,attribution_verified BOOLEAN)""")
c.execute("""INSERT INTO fixture_submission_observations VALUES
 ('u1',1,'a','2026-01-01',TRUE),('u1',1,'a','2026-01-02',TRUE),
 ('u1',1,'b','2026-01-02',TRUE),('u1',1,'b','2026-01-02',TRUE),
 ('u1',2,'a','2026-01-02',TRUE),('u1',3,'a','2026-01-02',TRUE),
 ('u1',4,'a','2026-01-02',TRUE),('u1',5,'a','2026-01-02',TRUE),
 ('u2',5,'a','2026-01-02',TRUE),('u1',6,'a','2026-01-02',TRUE),
 ('u1',7,'a','2026-01-02',FALSE),('u1',8,'a','2026-01-02',TRUE),
 ('u1',99,'missing','2026-01-02',TRUE)
 """)
c.execute("CREATE TABLE fixture_users AS SELECT unnest(['u1','u2','u0']) AS user_id")
scope={'con':c,'datasets':['fixture'],'pd':pd,'display':lambda *args:None}

# Red: thiếu bước chuẩn bị thì hợp đồng dữ liệu chưa tồn tại.
try:
    c.sql('SELECT * FROM fixture_user_counts').fetchall()
except duckdb.CatalogException:
    print('RED: missing preparation tables (expected)')
else:
    raise AssertionError('Expected missing preparation')

for i in [9,11,13,15]:
    exec(nb['cells'][i]['source'],scope)
assert c.sql('SELECT count(*) FROM fixture_submissions').fetchone()[0]==8
assert c.sql('SELECT verdict FROM fixture_submissions WHERE submission_id=1').fetchone()[0]=='WRONG_ANSWER'
assert scope['audit']['fixture']['latest_verdict_conflicts']==1
assert scope['audit']['fixture']['unmatched_observations']==1
assert scope['audit']['fixture']['unverified_observations']==1
assert c.sql('SELECT count(*) FROM fixture_user_submissions WHERE submission_id=5').fetchone()[0]==2
assert c.sql('SELECT count(*) FROM fixture_user_submissions WHERE submission_id=7').fetchone()[0]==0
assert c.sql("SELECT attempts_to_ac FROM fixture_first_ac WHERE user_id='u1' AND problem_id='p'").fetchone()[0]==2
assert c.sql("SELECT count(*) FROM fixture_first_ac WHERE problem_id='q'").fetchone()[0]==0
assert c.sql('SELECT count(*) FROM fixture_pairs').fetchone()[0]==5
assert c.sql('SELECT count(*) FROM fixture_pairs WHERE has_ac').fetchone()[0]==4
assert c.sql("SELECT submissions,attempted,ac FROM fixture_user_counts WHERE user_id='u0'").fetchone()==(0,0,0)
assert c.sql('SELECT count(*) FROM fixture_submissions WHERE verdict=\'UNKNOWN\'').fetchone()[0]==1
c.execute("""CREATE TABLE cf5000_problem_versions (
 problem_id VARCHAR,rating INTEGER,tags VARCHAR[],observed_time TIMESTAMPTZ,
 source_reference VARCHAR,source_kind VARCHAR)""")
c.execute("""INSERT INTO cf5000_problem_versions VALUES
 ('p',800,['old'],'2026-01-01','old','current_api'),
 ('p',1000,['other'],'2026-01-02','a','current_api'),
 ('p',1500,['dp','dp'],'2026-01-02','z','current_api'),
 ('q',NULL,[],'2026-01-02','z','current_api'),
 ('r',2000,['future'],'2026-01-03','wayback','wayback')""")
exec(nb['cells'][17]['source'],scope)
assert c.sql('SELECT count(*) FROM catalog').fetchone()[0]==2
assert c.sql("SELECT rating FROM catalog WHERE problem_id='p'").fetchone()[0]==1500
assert c.sql("SELECT problems FROM fixture_tags WHERE tag='dp'").fetchone()[0]==1
assert c.sql("SELECT in_catalog FROM fixture_problems WHERE problem_id='r'").fetchone()[0] is False
assert c.sql("SELECT len(tags) FROM catalog WHERE problem_id='q'").fetchone()[0]==0
print('GREEN: 18 synthetic fixture assertions passed; all code cells compile')
