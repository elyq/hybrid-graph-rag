class cuttingAction(ActionDesignatorDescription):
    """Description of the action to cut a fruit."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        fruit: ObjectDesignatorDescription

        @with_tree
        def perform(self) -> Any:
            # Perform the cutting action using appropriate motions
            NavigateActionDescription(target_location=self.fruit).resolve().perform()
            GraspActionDescription(object_designator=self.fruit).resolve().perform()
            CuttingMotion(self.fruit).resolve().perform()
            ReleaseActionDescription(object_designator=self.fruit).resolve().perform()

        def to_sql(self) -> ORMcuttingAction:
            return ORMcuttingAction(
                fruit=self.fruit,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            # Insert into DB through ORMClass
            orm_action = self.to_sql()
            session.add(orm_action)
            session.commit()
            return orm_action

    def __init__(self, fruit_description: ObjectDesignatorDescription, resolver=None):
        super(cuttingAction, self).__init__(resolver)
        self.fruit_description = fruit_description

    def ground(self) -> Action:
        return self.Action(self.fruit_description.resolve())

    def __iter__(self):
        yield self.fruit_description