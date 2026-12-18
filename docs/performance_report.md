# PayLink Performance Test Report

## Objective
Verify that the TopUpNet mock endpoint can handle the target load of 100 requests per second for 60 seconds.

## Test scope
- Target endpoint used for the recorded test: `POST http://localhost:8003/api/v1/topups`
- Service: TopUpNet Mock
- Target request rate: 100 requests/second
- Test duration: 60 seconds
- Expected total requests: 6,000
- Maximum client concurrency: 200
- Uvicorn workers: 1
- Each request used a unique payment reference.

## Results

| Metric | Result |
|---|---:|
| Completed requests | 6,000 |
| Accepted requests | 6,000 |
| Failed requests | 0 |
| HTTP 200 responses | 6,000 |
| Actual request start rate | 100.01 req/sec |
| Completion throughput | 99.95 req/sec |
| Average HTTP latency | 49.74 ms |
| P95 HTTP latency | 63 ms |
| Maximum HTTP latency | 125 ms |
| Average semaphore wait | 0 ms |
| P95 semaphore wait | 0 ms |

## Conclusion
The recorded TopUpNet Mock POST test handled the target load in the tested local environment. All 6,000 requests were accepted with HTTP 200 responses and no reported failures.

## Port mapping clarification
The recorded test endpoint uses host port `8003`. The current integrated Docker Compose configuration maps the TopUpNet mock to host port `8103` to avoid conflicts with other local services.

The current endpoint is therefore:

`POST http://localhost:8103/api/v1/topups`

The port mapping change does not alter the historical performance measurements above. The test has not been re-measured on the current host port as part of this report update.

## Limitations
- This test targets the TopUpNet Mock endpoint directly.
- It does not measure the complete PayLink payment flow.
- It does not establish that all biller integrations or a production deployment can sustain the same throughput.
- Results are specific to the tested local environment and configuration.
