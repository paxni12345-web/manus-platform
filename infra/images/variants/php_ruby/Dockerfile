# Sandbox variant image: php_ruby
FROM debian:bookworm-slim

LABEL org.iris.variant="php_ruby" org.iris.nonroot="true"
# pinned-dep: php8.2-cli=8.2.24
# pinned-dep: composer=2.7.9
# pinned-dep: ruby3.1=3.1.2
# pinned-dep: bundler=2.5.22

RUN groupadd -r sandbox && useradd -r -g sandbox -m -s /bin/sh sandbox
WORKDIR /workspace
RUN chown sandbox:sandbox /workspace
USER sandbox
CMD ["sleep", "infinity"]
