# Node: CuttingAction.__iter__
# ID: CuttingAction.__iter___d78b36ce
# Score: 0.7020915683627538
# Source: framework

    def __iter__(self):
        for object_, grasp, arm in itertools.product(
            iter(self.object_designator_description), self.grasps, self.arms
        ):
            yield self.Action(
                object_,
                arm,
                grasp,
                slice_thickness=0.05,
                tool="big_knife",
                technique="slicing",
            )