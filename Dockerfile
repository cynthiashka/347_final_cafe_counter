# build from official light base img
# note: here single stage because both env share same image content!
FROM python:3.11-slim

# define working dir inside container
WORKDIR /code

# copy app requirements and install dependencies before running the script
COPY app/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# copy app code (frozen for PROD environment)
COPY app/ .

# indicate on which port container will listen
EXPOSE 5000

# define launching commands when container starts
CMD ["python", "app.py"]
