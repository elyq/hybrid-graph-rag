class pickupAction(ActionDesignatorDescription):
    """ActionDesignatorDescription for picking up an object."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription
        arm: Arms = Arms.RIGHT
        grasp_description: GraspDescription = GraspDescription(ApproachDirection.FRONT, VerticalAlignment.NoAlignment, False)

        @with_tree
        def perform(self) -> Any:
            # Park arms before picking up
            ParkArmsActionDescription([Arms.BOTH]).resolve().perform()
            # Move to the object
            pickup_pose = CostmapLocation(target=self.object_designator, reachable_arm=self.arm)
            NavigateActionDescription(target_location=pickup_pose).resolve().perform()
            # Pick up the object
            PickUpActionDescription(
                object_designator=self.object_designator,
                arm=[self.arm],
                grasp_description=self.grasp_description
            ).resolve().perform()
            # Optionally, park arms after pickup
            ParkArmsActionDescription([Arms.BOTH]).resolve().perform()

        def to_sql(self) -> ORMpickupAction:
            return ORMpickupAction(
                object_designator=self.object_designator,
                arm=self.arm,
                grasp_description=self.grasp_description
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            orm_action = self.to_sql()
            session.add(orm_action)
            session.commit()
            return orm_action

    def __init__(self, object_designator: ObjectDesignatorDescription, arm: Arms = Arms.RIGHT, grasp_description: GraspDescription = GraspDescription(ApproachDirection.FRONT, VerticalAlignment.NoAlignment, False), resolver=None):
        super(pickupAction, self).__init__(resolver)
        self.object_designator = object_designator
        self.arm = arm
        self.grasp_description = grasp_description

    def ground(self) -> Action:
        return self.Action(
            self.object_designator.resolve(),
            self.arm,
            self.grasp_description
        )

    def __iter__(self):
        yield self.object_designator