class pickupAction(ActionDesignatorDescription):
    """Description of the action to pick up an object."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription
        arm: Arms
        grasp_description: GraspDescription

        @with_tree
        def perform(self) -> Any:
            # Perform the pick up action using the specified arm and grasp description
            PickUpActionDescription(
                object_designator=self.object_designator,
                arm=[self.arm],
                grasp_description=self.grasp_description
            ).resolve().perform()

        def to_sql(self) -> ORMpickupAction:
            # Convert the action to a SQL representation
            return ORMpickupAction(
                object_designator=self.object_designator,
                arm=self.arm,
                grasp_description=self.grasp_description
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            # Insert the action into the database
            orm_action = self.to_sql()
            session.add(orm_action)
            session.commit()
            return orm_action

    def __init__(self, object_designator: ObjectDesignatorDescription, arm: Arms, grasp_description: GraspDescription, resolver=None):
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
        yield self.arm
        yield self.grasp_description