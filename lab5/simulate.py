import base64
import json
import sys

import requests

from app import app, sign

order_id, status = sys.argv[1], sys.argv[2]
amount = float(sys.argv[3]) if len(sys.argv) > 3 else 1000

info = {"order_id": order_id, "status": status, "amount": amount, "currency": "UAH"}
data = base64.b64encode(json.dumps(info).encode()).decode()
resp = requests.post(app.config["BASE_URL"] + "/callback", data={"data": data, "signature": sign(data)})
print(resp.status_code, resp.text)
