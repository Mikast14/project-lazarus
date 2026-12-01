# One module per station. Each exposes:
#   bp            a Flask Blueprint with that station's endpoints (mounted at /api/<station>)
#   seed(conn, users)  inserts the station's fictional test data; users maps username -> id
from . import edmunds, mann, miller

PLANETS = [miller, mann, edmunds]
