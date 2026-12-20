from utils.tcp_congestion import simulate_cwnd


def test_simulate_cwnd_slow_start_and_loss():
    hist = simulate_cwnd(5, ssthresh=4, loss_round=4)
    assert hist == [1, 2, 4, 5, 1]
