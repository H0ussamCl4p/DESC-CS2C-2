FROM wazuh/wazuh-manager:4.14.12 AS manager-full
RUN rm -rf /var/ossec/tmp/vd_* /var/cache/dnf /var/ossec/queue/indexer/* /var/ossec/queue/vd/* \
    && find /var/ossec/framework/python -name "*.a" -delete

FROM scratch AS manager
COPY --from=manager-full / /
ENTRYPOINT ["/init"]

FROM wazuh/wazuh-indexer:4.14.12 AS indexer-full
USER root
RUN cd /usr/share/wazuh-indexer \
    && for plugin in plugins/*; do case "$plugin" in \
         */opensearch-security|*/opensearch-job-scheduler|*/opensearch-index-management) ;; \
         *) rm -rf "$plugin" ;; \
       esac; done \
    && rm -rf performance-analyzer-rca /var/cache/dnf

FROM scratch AS indexer
COPY --from=indexer-full / /
ENV USER=wazuh-indexer GROUP=wazuh-indexer NAME=wazuh-indexer INSTALL_DIR=/usr/share/wazuh-indexer
USER wazuh-indexer
WORKDIR /usr/share/wazuh-indexer
ENTRYPOINT ["/entrypoint.sh"]
