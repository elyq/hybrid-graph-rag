class cuttingAction(ActionDesignatorDescription):
    """ActionDesignator for cutting a fruit."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        fruit: Object

        @with_tree
        def perform(self) -> Any:
            # Move to the fruit
            MoveTCPMotion(target=self.fruit.pose).resolve().perform()
            # Grasp a knife
            knife = ObjectDesignatorDescription(type="knife").resolve()
            GraspMotion(object=knife).resolve().perform()
            # Move knife to fruit
            MoveTCPMotion(target=self.fruit.pose, tool=knife).resolve().perform()
            # Perform cutting motion
            CuttingMotion(object=self.fruit, tool=knife).resolve().perform()
            # Retract knife
            RetractMotion(tool=knife).resolve().perform()

        def to_sql(self) -> ORMcuttingAction:
            return ORMcuttingAction(
                fruit=self.fruit,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            orm_action = self.to_sql()
            session.add(orm_action)
            session.commit()
            return orm_action

    def __init__(self, fruit: ObjectDesignatorDescription, resolver=None):
        super(cuttingAction, self).__init__(resolver)
        self.fruit = fruit

    def ground(self) -> Action:
        return self.Action(self.fruit.resolve())

    def __iter__(self):
        yield self.fruit