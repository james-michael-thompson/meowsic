# Meowsic - MIDI to Audio Rendering Service
FROM ubuntu:24.04

# Avoid interactive prompts during package installation
ENV DEBIAN_FRONTEND=noninteractive

# Install system dependencies and sfizz build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 \
    python3-pip \
    python3-venv \
    ffmpeg \
    git \
    git-lfs \
    ca-certificates \
    # Build dependencies for sfizz
    cmake \
    build-essential \
    pkg-config \
    libsndfile1-dev \
    libsamplerate0-dev \
    && rm -rf /var/lib/apt/lists/*

# Build and install sfizz from source
WORKDIR /tmp
RUN git clone --depth 1 --branch 1.2.3 https://github.com/sfztools/sfizz.git && \
    cd sfizz && \
    git submodule update --init --recursive && \
    cmake -B build -DCMAKE_BUILD_TYPE=Release \
        -DSFIZZ_JACK=OFF \
        -DSFIZZ_VST=OFF \
        -DSFIZZ_AU=OFF \
        -DSFIZZ_LV2=OFF \
        -DSFIZZ_SHARED=OFF \
        -DSFIZZ_RENDER=ON && \
    cmake --build build --target sfizz_render -j$(nproc) && \
    cp build/library/bin/sfizz_render /usr/local/bin/ && \
    cd / && rm -rf /tmp/sfizz

# Create instruments directory
RUN mkdir -p /instruments

# Download instruments
WORKDIR /instruments
RUN git lfs install

# Splendid Grand Piano (Public Domain) - acoustic piano, no attribution needed
RUN git clone --depth 1 https://github.com/sfzinstruments/SplendidGrandPiano.git piano_temp && \
    mkdir -p piano && \
    mv piano_temp/Samples piano/ && \
    mv piano_temp/Data piano/ && \
    mv "piano_temp/Splendid Grand Piano.sfz" piano/piano.sfz && \
    rm -rf piano_temp

# Discord GM Electric Pianos (CC0) - no attribution needed
# Note: Original SFZ files have very long envelope times which cause slow renders.
# We reduce hold/decay/release times to practical values for offline rendering.
RUN git clone --depth 1 https://github.com/sfzinstruments/Discord-SFZ-GM-Bank.git gm_temp && \
    mkdir -p rhodes && \
    cp -r "gm_temp/Discord GM/Melodic/005-Electric Piano 1" rhodes/samples && \
    cp "gm_temp/Discord GM/Melodic/005-Electric Piano 1.sfz" rhodes/rhodes.sfz && \
    sed -i 's|005-Electric Piano 1/|samples/|g' rhodes/rhodes.sfz && \
    sed -i 's/ampeg_sustain=0/<global> ampeg_sustain=0/g' rhodes/rhodes.sfz && \
    sed -i -E 's/ampeg_hold=[0-9]+(\.[0-9]+)?/ampeg_hold=0.01/g' rhodes/rhodes.sfz && \
    sed -i -E 's/ampeg_decay=[0-9]+(\.[0-9]+)?/ampeg_decay=1.5/g' rhodes/rhodes.sfz && \
    sed -i -E 's/ampeg_release=[0-9]+(\.[0-9]+)?/ampeg_release=0.3/g' rhodes/rhodes.sfz && \
    mkdir -p epiano && \
    cp -r "gm_temp/Discord GM/Melodic/003-Electric Grand Piano" epiano/samples && \
    cp "gm_temp/Discord GM/Melodic/003-Electric Grand Piano.sfz" epiano/epiano.sfz && \
    sed -i 's|003-Electric Grand Piano/|samples/|g' epiano/epiano.sfz && \
    sed -i 's|//<master>|<global> ampeg_sustain=0|g' epiano/epiano.sfz && \
    sed -i -E 's/ampeg_hold=[0-9]+(\.[0-9]+)?/ampeg_hold=0.01/g' epiano/epiano.sfz && \
    sed -i -E 's/ampeg_decay=[0-9]+(\.[0-9]+)?/ampeg_decay=1.5/g' epiano/epiano.sfz && \
    sed -i -E 's/ampeg_release=[0-9]+(\.[0-9]+)?/ampeg_release=0.3/g' epiano/epiano.sfz && \
    rm -rf gm_temp

# Meatbass (CC0) - upright bass
RUN git clone --depth 1 https://github.com/sfzinstruments/karoryfer.meatbass.git bass_temp && \
    mkdir -p bass && \
    mv bass_temp/Samples bass/ && \
    mv bass_temp/Programs/* bass/ && \
    mv bass/pizz_six_map.sfz bass/bass.sfz && \
    rm -rf bass_temp

# Bigcat Cello (CC0) - cello
RUN git clone --depth 1 https://github.com/sfzinstruments/karoryfer-bigcat.cello.git cello_temp && \
    mkdir -p cello && \
    mv cello_temp/Samples cello/ && \
    mv cello_temp/Programs/* cello/ && \
    mv cello/arco_map.sfz cello/cello.sfz 2>/dev/null || \
    mv cello/sustain.sfz cello/cello.sfz 2>/dev/null || \
    find cello -name "*.sfz" -type f | head -1 | xargs -I {} mv {} cello/cello.sfz && \
    rm -rf cello_temp

# Gogodze Drums (CC0) - drum kit
RUN git clone --depth 1 https://github.com/sfzinstruments/karoryfer.gogodze-phu-vol-ii.git drums_temp && \
    mkdir -p drums && \
    mv drums_temp/Samples drums/ && \
    mv drums_temp/Programs/* drums/ && \
    find drums -name "*.sfz" -type f | head -1 | xargs -I {} cp {} drums/drums.sfz && \
    rm -rf drums_temp

# Create license file - all instruments are CC0/Public Domain (no attribution required)
RUN echo "All instruments in this image are CC0 or Public Domain.\n\
No attribution is required for any use.\n\
=====================================\n\n\
Splendid Grand Piano - Public Domain\n\
  Original samples released by Akai (early 2000s)\n\
  SFZ mapping by kinwie\n\n\
Rhodes (Electric Piano 1) - CC0\n\
  Author: Jeff Learman\n\n\
Electric Piano (CP80-style) - CC0\n\
  Original samples: Greg Sullivan\n\
  GM mapping: Jeff Learman\n\n\
Meatbass - CC0\n\
  Author: Karoryfer Samples\n\n\
Bigcat Cello - CC0\n\
  Authors: Karoryfer Samples, Bigcat Instruments\n\n\
Gogodze Phu Vol II Drums - CC0\n\
  Author: Karoryfer Samples\n" > /instruments/LICENSES.txt

# Create app directory
WORKDIR /app

# Create virtual environment
RUN python3 -m venv /app/venv
ENV PATH="/app/venv/bin:$PATH"

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY renderers/ ./renderers/
COPY app.py .

# Environment configuration
ENV INSTRUMENT_DIR=/instruments
ENV DEFAULT_INSTRUMENT=piano
ENV SAMPLE_RATE=44100

# Expose port
EXPOSE 5000

# Run the application with gunicorn for production
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "2", "--timeout", "300", "app:app"]
