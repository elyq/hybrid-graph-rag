# Node: DetectAction
# ID: DetectAction_d78b36ce
# Complexity Score: 28
# Reference Index: 0
# Source: sibling

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator loosely describing the object, e.g. only type.
        """

            @with_tree
        def perform(self) -> Any:
            return (
                DetectingMotion(object_type=self.object_designator.type)
                .resolve()
                .perform()
            )

            def to_sql(self) -> Base:
            raise NotImplementedError()

            def insert(
            self, session: sqlalchemy.orm.session.Session, *args, **kwargs
        ) -> Base:
            raise NotImplementedError()