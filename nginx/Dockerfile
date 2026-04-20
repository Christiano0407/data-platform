# data-platform/nginx/Dockerfile
FROM nginx:1.27-alpine AS production

# COPY configuration 
COPY nginx.conf /etc/nginx/nginx.conf

# Validation to the run: docker compose up --build

EXPOSE 80 443

CMD [ "nginx", "-g", "daemon off;" ]