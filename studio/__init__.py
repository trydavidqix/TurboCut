import os

# numpy's maths library sets memory aside for every processor core the moment it loads (about 450 MB on 16 threads), and
# TurboCut never does the kind of sums that use it. Set before anything imports numpy; a value set by hand wins.
os.environ.setdefault("OPENBLAS_NUM_THREADS", "2")
