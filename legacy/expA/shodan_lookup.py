from shodan import Shodan
from datetime import date
import json

instancesIP = ['...']
today = date.today()
API_KEY = ''
output_filename = f'shodan-{today}.json'
api = Shodan(API_KEY)
json_list = []

for ip in instancesIP:
	try:
		info = api.host(ip)
		print(info)

		json_list.append(info)

	except Exception as e:
		print ("\nNot found IP: "+ ip + "\n")



json_file = open(output_filename, "a")
json_file.write(json.dumps(json_list))
json_file.close()
