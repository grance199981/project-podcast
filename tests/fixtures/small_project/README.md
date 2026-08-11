# Tiny Weather Cache

Tiny Weather Cache is a fictional command-line service that stores recent weather responses for five minutes. It demonstrates a small Python package with a clear entry point and intentionally simple documentation.

## Why it exists

Repeated requests for the same city waste time and network capacity. The cache returns a recent response when one is available and asks the upstream provider only when necessary.

## Usage

Run `python -m tiny_weather_cache Beijing` to request a city forecast.

