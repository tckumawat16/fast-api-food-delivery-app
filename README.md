## Steps for project setup
# 1. execute the init_db.sql script in the repo's home directory
    psql -U postgres -f init_db.sql

# 2. create python virtual environment in project home directory
    python -m venv venv

# 3. activate python virtual environment
    # Linux/MacOS
    source venv/bin/activate

    # windows powershell
    venv\Scripts\Activate.ps1

    # windows cmd
    venv\Scripts\activate

# 4. install python packages
    pip install -r requirements.txt

# 5. Run app 
    uvicorn app.main:app --reload

# 6. API server should accessible using localhost:8000
