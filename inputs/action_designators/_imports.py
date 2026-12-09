#! pylint: skip-file
# type: ignore

import dataclasses
import itertools
import time
from typing import List, Optional, Any, Tuple, Union

import math
import sqlalchemy.orm

from .location_designator import CostmapLocation
from .motion_designator import *
from .object_designator import ObjectDesignatorDescription, BelieveObject, ObjectPart
from ..orm.action_designator import (
    ParkArmsAction as ORMParkArmsAction,
    NavigateAction as ORMNavigateAction,
    PickUpAction as ORMPickUpAction,
    PlaceAction as ORMPlaceAction,
    MixingAction as ORMMixingAction,
    MoveTorsoAction as ORMMoveTorsoAction,
    SetGripperAction as ORMSetGripperAction,
    CuttingAction as ORMCuttingAction,
    Action as ORMAction,
)
from ..orm.base import Quaternion, Position, Base, RobotState, MetaData
from ..plan_failures import ObjectUnfetchable, ReachabilityFailure
from ..robot_descriptions import robot_description
from ..task import with_tree
from ..enums import Arms
from ..designator import ActionDesignatorDescription
from ..bullet_world import BulletWorld
from ..pose import Pose
from ..helper import multiply_quaternions, axis_angle_to_quaternion
