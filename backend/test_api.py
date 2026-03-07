import urllib.request
import json

def test():
    try:
        url = "http://localhost:8000/placas"
        with urllib.request.urlopen(url) as response:
            status = response.getcode()
            print(f"Status Code: {status}")
            if status == 200:
                data = json.loads(response.read().decode())
                print(f"Número de planchas recibidas: {len(data)}")
                if data:
                    print("Estructura de la primera plancha:")
                    print(json.dumps(data[0], indent=2))
            else:
                print(f"Error Code: {status}")
    except Exception as e:
        print(f"Error al conectar con la API: {e}")

if __name__ == "__main__":
    test()
