class mixingAction(ActionDesignatorDescription):
    """Description of the mixing action."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_to_mix: ObjectDesignatorDescription

        @with_tree
        def perform(self) -> Any:
            with simulated_robot:
                NavigateAction(target_locations=[CostmapLocation(target=self.object_to_mix.resolve(), reachable_for=ObjectDesignatorDescription(names=["pr2"]).resolve()).resolve().pose]).resolve().perform()
                PickUpAction(object_designator_description=self.object_to_mix, arms=[Arms.LEFT, Arms.RIGHT], grasps=[ApproachDirection.FRONT, ApproachDirection.LEFT, ApproachDirection.RIGHT, VerticalAlignment.TOP]).resolve().perform()
                MoveTCPMotion(target_pose=PoseStamped.from_list([0.5, 0.5, 0.5], [0, 0, 0, 1])).resolve().perform()
                ClosingMotion().resolve().perform()
                MoveTCPMotion(target_pose=PoseStamped.from_list([0.5, 0.5, 0.5], [0, 0, 0, 1])).resolve().perform()
                PlaceAction(self.object_to_mix, target_locations=[CostmapLocation(target=self.object_to_mix.resolve(), reachable_for=ObjectDesignatorDescription(names=["pr2"]).resolve()).resolve().pose], arms=[Arms.LEFT, Arms.RIGHT]).resolve().perform()

        def to_sql(self) -> ORMmixingAction:
            return ORMmixingAction(
                object_to_mix=self.object_to_mix,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            session.add(self.to_sql())
            session.commit()
            return self.to_sql()

    def __init__(self, object_to_mix_description: ObjectDesignatorDescription, resolver=None):
        super(mixingAction, self).__init__(resolver)
        self.object_to_mix_description = object_to_mix_description

    def ground(self) -> Action:
        return self.Action(self.object_to_mix_description)

    def __iter__(self):
        yield self.object_to_mix_description