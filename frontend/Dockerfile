# Imagen de desarrollo: Vite dev server con hot reload.
# (Para producción se añadirá una etapa de build + nginx.)
FROM node:22-alpine

WORKDIR /app

COPY package.json package-lock.json* ./
RUN npm install

COPY . .

EXPOSE 5173

CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]
