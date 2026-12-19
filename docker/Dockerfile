FROM ubuntu:24.04
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates wget \
 && wget -O /etc/apt/keyrings/openfoam.asc https://dl.openfoam.org/gpg.key \
 && echo 'deb [signed-by=/etc/apt/keyrings/openfoam.asc] http://dl.openfoam.org/ubuntu noble main' > /etc/apt/sources.list.d/openfoam.list \
 && apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends openfoam13 \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /case
