FROM node:24

WORKDIR /usr/app
RUN curl -fsSL grft.dev/get/gg | sh && dpkg -i gg.deb && rm gg.deb
COPY package.json index.js forecasts.json ./
EXPOSE 80
CMD ["gg", "./package.json"]
