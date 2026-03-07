from app.database import SessionLocal, Placa
from sqlalchemy import text

def check():
    db = SessionLocal()
    try:
        # Check connection
        db.execute(text("SELECT 1"))
        print("Conexión con DB OK.")
        
        # Check query
        placas = db.query(Placa).all()
        print(f"Número de placas en DB: {len(placas)}")
        
        if placas:
            p = placas[0]
            print(f"Primera placa: ID={p.id}, Tipo={p.tipo}, Estado={p.estado}")
            
    except Exception as e:
        print(f"Error detectado: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    check()
