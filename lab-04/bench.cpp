#include <algorithm>
#include <array>
#include <atomic>
#include <chrono>
#include <cstddef>
#include <cstdint>
#include <iomanip>
#include <iostream>
#include <string>
#include <stdexcept>
#include <functional>
#include <thread>
#include <vector>

struct Mixed { char a; int b; char c; double d; short e; };
struct __attribute__((packed)) Packed { char a; int b; char c; double d; short e; };
struct Particle { float x, y, z, vx, vy, vz; std::uint32_t color; };

constexpr std::size_t count = 10'000'000;
using Clock = std::chrono::steady_clock;

template<class Run>
double elapsed(Run run) {
    auto start = Clock::now();
    run();
    return std::chrono::duration<double, std::milli>(Clock::now() - start).count();
}

void particles() {
    std::vector<Particle> aos(count, {1, 2, 3, 4, 5, 6, 0});
    std::vector<float> x(count, 1), y(count, 2), z(count, 3);
    std::vector<float> vx(count, 4), vy(count, 5), vz(count, 6);
    std::vector<std::uint32_t> color(count);
    auto step_a = [&] {
        for (auto& p : aos) {
            p.x += p.vx;
            p.y += p.vy;
            p.z += p.vz;
        }
    };
    auto step_s = [&] {
        for (std::size_t i = 0; i < count; ++i) {
            x[i] += vx[i];
            y[i] += vy[i];
            z[i] += vz[i];
        }
    };
    step_a();
    step_s();
    for (int i = 0; i < 5; ++i) {
        double a, s;
        if (i % 2 == 0) { a = elapsed(step_a); s = elapsed(step_s); }
        else { s = elapsed(step_s); a = elapsed(step_a); }
        std::cout << a << " " << s << "\n";
    }
    double sum = 0;
    for (std::size_t i = 0; i < count; ++i) {
        const auto& p = aos[i];
        if (p.x != x[i] || p.y != y[i] || p.z != z[i] || p.color != color[i])
            throw std::runtime_error("particle mismatch");
        sum += x[i] + y[i] + z[i];
    }
    std::cout << "sum = " << sum << "\n";
}

#ifndef CACHE_LINE
#define CACHE_LINE 64
#endif

using Counter = std::atomic<std::uint64_t>;
struct alignas(CACHE_LINE) Adjacent { Counter a{0}, b{0}; };
struct alignas(CACHE_LINE) Padded { Counter value{0}; };

double increment(Counter& a, Counter& b) {
    constexpr int repetitions = 100'000'000;
    std::atomic<int> ready{0};
    std::atomic<bool> start{false};
    auto worker = [&](Counter& counter) {
        ++ready;
        while (!start.load(std::memory_order_acquire)) std::this_thread::yield();
        for (int i = 0; i < repetitions; ++i)
            counter.fetch_add(1, std::memory_order_relaxed);
    };
    std::thread first(worker, std::ref(a)), second(worker, std::ref(b));
    while (ready.load() != 2) std::this_thread::yield();
    double ms = elapsed([&] {
        start.store(true, std::memory_order_release);
        first.join();
        second.join();
    });
    if (a.exchange(0) != repetitions || b.exchange(0) != repetitions)
        throw std::runtime_error("counter mismatch");
    return ms;
}

int main(int argc, char** argv) {
    std::string mode = argc > 1 ? argv[1] : "particles";
    std::cout << std::fixed << std::setprecision(3);
    if (mode == "layout") {
        Packed p{};
        auto address = &p.b;
        std::cout << sizeof(Mixed) << " " << sizeof(Packed) << " "
                  << offsetof(Packed, b) << " " << static_cast<const void*>(address) << "\n";
    } else if (mode == "particles") {
        particles();
    } else if (mode == "sharing" || mode == "adjacent") {
        Adjacent pair;
        std::array<Padded, 2> spaced;
        for (int i = 0; i < 5; ++i) {
            if (mode == "adjacent") {
                std::cout << increment(pair.a, pair.b) << "\n";
                continue;
            }
            double a, b;
            if (i % 2 == 0) {
                a = increment(pair.a, pair.b);
                b = increment(spaced[0].value, spaced[1].value);
            } else {
                b = increment(spaced[0].value, spaced[1].value);
                a = increment(pair.a, pair.b);
            }
            std::cout << a << " " << b << "\n";
        }
    } else return 1;
}
