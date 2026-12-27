FROM docker:29.10.2-dind AS docker

FROM debian:13-slim
RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates iptables nftables iproute2 procps python3 busybox \
 && rm -rf /var/lib/apt/lists/*
COPY --from=docker /usr/local/bin/ /usr/local/bin/
ADD --chmod=755 --checksum=sha256:cb3340bc6f990d86cb1bd0167f2e74fdf0c035238adac367960f623838f95a1c https://github.com/opencontainers/runc/releases/download/v1.5.4/runc.amd64 /usr/local/bin/runc
ADD --chmod=755 --checksum=sha256:5774caf8c8829ddd80581b8cb43b49ead741bc07d647c80b857d66674764bae7 https://github.com/containers/crun/releases/download/1.32/crun-1.32-linux-amd64 /usr/local/bin/crun
ADD --checksum=sha256:f0fa753df65a348c59eee21121c4ca5844a915e56b1891a2a877fe8efb84bcbb https://github.com/libracoder/kiri/releases/download/v0.3.4/kiri-lite_0.3.4_amd64.deb /tmp/kiri.deb
RUN dpkg -i /tmp/kiri.deb \
 && rm /tmp/kiri.deb \
 && mkdir -p /etc/docker \
 && echo '{"runtimes":{"crun":{"path":"/usr/local/bin/crun"}}}' > /etc/docker/daemon.json
VOLUME ["/var/lib/docker", "/var/lib/kiri-daemon", "/var/lib/kiri"]
COPY benchmark.py /benchmark.py
CMD ["python3", "-u", "/benchmark.py"]
