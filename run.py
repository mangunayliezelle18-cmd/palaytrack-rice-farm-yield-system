
import os
from app import create_app

app = create_app()

if __name__ == "__main__":
    production = str(app.config["ENVIRONMENT"]).lower() == "production"
    app.run(
        host="0.0.0.0" if production else "127.0.0.1",
        port=int(os.getenv("PORT", "5001")),
        debug=app.config["DEBUG"],
    )
