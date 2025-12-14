#!/bin/bash
docker ps -q --filter "ancestor=meowsic" | xargs -r docker stop
