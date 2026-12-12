# Region classification engine

A simulated sensor moves in a straight line past two regions, A and B. At every sample it gets two numbers,
`get_dist_a()` and `get_dist_b()`: the shortest distance to the boundary of region A and of region B.
The classifier uses only those two numbers to say, live, whether the sensor is **In A**, **In B** or **Outside**.

## Requirements
Python 3.9 or newer. The program itself needs no packages. Tests need `pytest`.
