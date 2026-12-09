class cuttingAction(ActionDesignatorDescription):
    """Description of the cutting action."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_to_cut: ObjectDesignatorDescription

        @with_tree
        def perform(self) -> Any:
            # Call appropriate Motion classes like: SomeMotion(...).resolve().perform()
            MoveAndCutActionDescription(object_designator=self.object_to_cut).resolve().perform()

        def to_sql(self) -> ORMcuttingAction:
            # TODO
            return ORMcuttingAction(
                object_to_cut=self.object_to_cut,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            # TODO: insert into DB through ORMClass
            session.add(self.to_sql())
            session.commit()


    def __init__(self, object_to_cut_description: ObjectDesignatorDescription, resolver=None):
        super(cuttingAction, self).__init__(resolver)
        self.object_to_cut_description = object_to_cut_description

    def ground(self) -> Action:
        return self.Action(self.object_to_cut_description.resolve())

    def __iter__(self):
         yield self.object_to_cut_description