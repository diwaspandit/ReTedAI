FROM kong:3.9

COPY kong.yml render-routes.awk start-kong.sh /opt/retedai/

ENTRYPOINT ["/bin/sh", "/opt/retedai/start-kong.sh"]
CMD ["kong", "docker-start"]
