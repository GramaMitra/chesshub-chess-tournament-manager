import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from chesshub.database import Database
from chesshub.services import *
from chesshub.repositories import *
db = Database.configure(os.environ["CHESSHUB_DSN"])
print(len(PlayerRepository().list_all()), "pemain")
rs = RoundService()
ctx = RoundRepository().pairing_context(2, 3)
print(rs.strategy.pair(ctx))
print(StatsService().standings(1)[0])
print(ReplayService().load(1).moves[:2], len(ReplayService().load(1)))
