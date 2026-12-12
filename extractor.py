import re
import requests
import datetime

# quick (and bad) XML-to-JSON converter for FMI WFS api multipoint queries

params = [
    "Pressure", "Temperature", "GeopHeight", "DewPoint", "WindDirection", "WindSpeedMS", "PrecipitationAmount", "Visibility", "WindGust"
]

position_params = [
    "lat", "lng", "ts"
]

fmi_harmonie_point = f"https://opendata.fmi.fi/wfs?service=WFS&version=2.0.0&request=getFeature&storedquery_id=fmi::forecast::harmonie::surface::point::multipointcoverage&parameters={",".join(params)}&place="


def keymap(arr, keys):
    k = len(keys)
    res = []
    for i in range(0, len(arr), k):
        x = 0
        obj = {}
        for key in keys:
            v = None
            try:
                v = float(arr[i+x])
            except:
                print("Can't parse value from", key)
            obj[key] = v
            x+=1
        res.append(obj)
    return res

def get_weather(place):
    res = requests.get(fmi_harmonie_point+place)
    if res.status_code != 200:
        raise Exception("Invalid response from FMI wfs")

    data = extract(res.text)

    vals = keymap(data[0], params)
    positions = keymap(data[1], position_params)

    processed = list(map(lambda x: vals[x] | (positions[x] | {"time": datetime.datetime.fromtimestamp(positions[x]["ts"])}), range(len(positions))))

    return processed

# please do not acually parse XML like this in real applications
def extract(xml):
    def content(tag):
        match = re.search(
            rf"<{tag}(?:\s[^>]*)?>(.*?)</{tag}>",
            xml,
            re.DOTALL,
        )
        if not match:
            raise ValueError(f"Missing tag: {tag}")
        return match.group(1).strip().replace("\n", "").split()

    return content("gml:doubleOrNilReasonTupleList"), content("gmlcov:positions")


if __name__ == "__main__":
    a = get_weather("helsinki")
    print(a)
