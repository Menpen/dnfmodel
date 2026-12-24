"""dnf_resources / kit 需要的工作目录. 由 paths.py 通过环境变量给出"""
import os
from pathlib import Path
WORK=Path(os.environ['DNFMODEL_HOME']); LOCAL=WORK/'.local'
