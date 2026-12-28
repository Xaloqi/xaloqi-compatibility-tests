# The OpenSOVD Classic Diagnostic Adapter (Apache-2.0), built from source at a
# pinned commit with --features can, plus what cda/run_cda.sh needs to run an
# EDS native_sim ECU next to it over vxcan. No ODX tooling is in this image:
# the MDD is a committed fixture (see cda/README.md).
#
# Build: docker build --build-arg CDA_COMMIT=... --build-arg RUST_VERSION=... cda/
ARG RUST_VERSION=1.88.0

FROM rust:${RUST_VERSION}-bookworm AS build
ARG CDA_COMMIT
RUN test -n "${CDA_COMMIT}" || { echo "CDA_COMMIT build-arg is required" >&2; exit 1; }
WORKDIR /src
RUN git init -q . \
 && git remote add origin https://github.com/eclipse-opensovd/classic-diagnostic-adapter.git \
 && git fetch -q --depth 1 origin "${CDA_COMMIT}" \
 && git checkout -q FETCH_HEAD \
 && test "$(git rev-parse HEAD)" = "${CDA_COMMIT}"
RUN cargo build --release --locked --features can -p opensovd-cda

FROM ubuntu:24.04
ARG CDA_COMMIT
ENV DEBIAN_FRONTEND=noninteractive
# libc6:i386: the EDS native_sim zephyr.exe is a 32-bit host program.
RUN dpkg --add-architecture i386 \
 && apt-get update -qq \
 && apt-get install -y -qq --no-install-recommends \
      iproute2 can-utils curl jq ca-certificates libc6:i386 \
 && rm -rf /var/lib/apt/lists/*
COPY --from=build /src/target/release/opensovd-cda /usr/local/bin/opensovd-cda
COPY --from=build /src/LICENSE /src/NOTICE /usr/share/doc/opensovd-cda/
LABEL org.opencontainers.image.source="https://github.com/Xaloqi/xaloqi-compatibility-tests" \
      org.opencontainers.image.description="OpenSOVD CDA (--features can) for the compat-tests CDA job" \
      org.opencontainers.image.licenses="Apache-2.0" \
      io.xaloqi.cda.commit="${CDA_COMMIT}"
