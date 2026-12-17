

import asyncio
import statistics
import uuid
from collections import Counter

import httpx


BASE_URL = "http://localhost:8003"
REQUESTS_PER_SECOND = 100
DURATION_SECONDS = 60
TOTAL_REQUESTS = REQUESTS_PER_SECOND * DURATION_SECONDS
MAX_CONCURRENCY = 200


def percentile(values, percent):
    ordered = sorted(values)
    index = int(percent * (len(ordered) - 1))
    return ordered[index] * 1000


async def send_payment(client, semaphore, reference, results, scheduled_at):
    loop = asyncio.get_running_loop()

    delay = scheduled_at - loop.time()
    if delay > 0:
        await asyncio.sleep(delay)

    waiting_started = loop.time()

    async with semaphore:
        started = loop.time()

        try:
            response = await client.post(
                f"{BASE_URL}/api/v1/topups",
                json={
                    "payment_reference": reference,
                    "mobile_number": "01000000000",
                    "amount_egp": "10.00",
                },
            )

            data = response.json()

            finished = loop.time()

            results.append({
                "status": response.status_code,
                "accepted": (
                    response.status_code == 200
                    and data.get("status") == "accepted"
                ),
                "arrival_delay": waiting_started - scheduled_at,
                "semaphore_wait": started - waiting_started,
                "latency": finished - started,
                "total_elapsed": finished - scheduled_at,
                "started": started,
                "finished": finished,
            })

        except Exception as exc:
            finished = loop.time()

            results.append({
                "status": "ERROR",
                "accepted": False,
                "arrival_delay": waiting_started - scheduled_at,
                "semaphore_wait": started - waiting_started,
                "latency": finished - started,
                "total_elapsed": finished - scheduled_at,
                "started": started,
                "finished": finished,
                "error": str(exc),
            })


async def main():
    run_id = uuid.uuid4().hex[:8]
    semaphore = asyncio.Semaphore(MAX_CONCURRENCY)
    results = []

    limits = httpx.Limits(
        max_connections=MAX_CONCURRENCY,
        max_keepalive_connections=MAX_CONCURRENCY,
    )

    async with httpx.AsyncClient(
        limits=limits,
        timeout=30,
    ) as client:

        loop = asyncio.get_running_loop()
        start = loop.time() + 1

        tasks = [
            asyncio.create_task(
                send_payment(
                    client,
                    semaphore,
                    f"LOAD-{run_id}-{i:06d}",
                    results,
                    start + i / REQUESTS_PER_SECOND,
                )
            )
            for i in range(TOTAL_REQUESTS)
        ]

        await asyncio.gather(*tasks)

    accepted = sum(r["accepted"] for r in results)
    failed = len(results) - accepted

    if results:
        first_start = min(r["started"] for r in results)
        last_start = max(r["started"] for r in results)
        last_finish = max(r["finished"] for r in results)

        actual_start_rate = (
            (len(results) - 1) / (last_start - first_start)
            if len(results) > 1 and last_start > first_start
            else 0
        )

        completion_throughput = (
            len(results) / (last_finish - first_start)
            if last_finish > first_start
            else 0
        )

        arrival_delays = [r["arrival_delay"] for r in results]
        semaphore_waits = [r["semaphore_wait"] for r in results]
        latencies = [r["latency"] for r in results]
        total_elapsed = [r["total_elapsed"] for r in results]

        print("\n========== LOAD TEST DIAGNOSTICS ==========")
        print(f"Target: {REQUESTS_PER_SECOND} req/sec")
        print(f"Duration target: {DURATION_SECONDS} sec")
        print(f"Completed: {len(results)}")
        print(f"Accepted: {accepted}")
        print(f"Failed: {failed}")
        print(f"Actual request start rate: {actual_start_rate:.2f} req/sec")
        print(f"Completion throughput: {completion_throughput:.2f} req/sec")
        print(f"HTTP statuses: {dict(Counter(str(r['status']) for r in results))}")

        print("\n--- Arrival scheduling delay ---")
        print(f"Average: {statistics.mean(arrival_delays) * 1000:.2f} ms")
        print(f"P95: {percentile(arrival_delays, 0.95):.2f} ms")

        print("\n--- Semaphore wait ---")
        print(f"Average: {statistics.mean(semaphore_waits) * 1000:.2f} ms")
        print(f"P95: {percentile(semaphore_waits, 0.95):.2f} ms")
        print(f"Max: {max(semaphore_waits) * 1000:.2f} ms")

        print("\n--- HTTP latency ---")
        print(f"Average: {statistics.mean(latencies) * 1000:.2f} ms")
        print(f"P95: {percentile(latencies, 0.95):.2f} ms")
        print(f"Max: {max(latencies) * 1000:.2f} ms")

        print("\n--- Total elapsed from scheduled time ---")
        print(f"Average: {statistics.mean(total_elapsed) * 1000:.2f} ms")
        print(f"P95: {percentile(total_elapsed, 0.95):.2f} ms")
        print(f"Max: {max(total_elapsed) * 1000:.2f} ms")

        print("===========================================")


if __name__ == "__main__":
    asyncio.run(main())
