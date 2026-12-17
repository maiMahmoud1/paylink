# PayLink Performance Test Report

## Objective
Verify that the TopUpNet mock endpoint can handle the target load of 100 requests per second for 60 seconds.

## Test Scope
- Target endpoint: `POST http://localhost:8003/api/v1/topups`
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
The TopUpNet Mock POST endpoint successfully handled the target load of 100 requests per second for 60 seconds under the tested local environment.

All 6,000 requests were accepted with HTTP 200 responses and no failures.

## Limitations
- This test targets the TopUpNet Mock POST endpoint directly.
- It does not measure the complete PayLink payment flow.
- It does not establish that all biller integrations or the production deployment can sustain the same throughput.
- The result should be considered specific to the tested local environment and configuration.
