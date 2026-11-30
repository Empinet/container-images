ARG BASE_IMAGE=local_discourse/discourse-build:latest
FROM ${BASE_IMAGE}
LABEL org.opencontainers.image.source="https://github.com/Empinet/container-images"
ENV DISCOURSE_HOSTNAME="" DISCOURSE_SKIP_EMAIL_SETUP=0
COPY --chmod=755 initialize.sh /usr/local/bin/discourse-initialize
CMD ["/usr/local/bin/discourse-initialize"]
