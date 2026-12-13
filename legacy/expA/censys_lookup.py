from censys.search import CensysHosts
from datetime import date
import json

API_ID = ''
API_SECRET = ''
api = CensysHosts(API_ID, API_SECRET)

json_list = []
today = date.today()
output_filename = f'censys-{today}.json'

instancesIP = ['...']

for ip in instancesIP:
      result = api.view(ip)
      json_list.append(result)
      print(result)

json_file = open(output_filename, "a")
json_file.write(json.dumps(json_list))
json_file.close()
