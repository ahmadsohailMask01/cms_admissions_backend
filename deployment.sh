docker rm -f bzu-admissions-backend

docker build --no-cache -t bzu-admissions-backend .

docker run --restart=always  -d -p 6005:5005  --name bzu-admissions-backend bzu-admissions-backend
