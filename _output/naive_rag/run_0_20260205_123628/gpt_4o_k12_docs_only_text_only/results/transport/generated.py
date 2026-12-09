class transportAction(ActionDesignatorDescription):
    """Description of the action to transport a box."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        # Parameters as dataclass fields with type hints
        box: ObjectDesignatorDescription
        destination: LocationDesignatorDescription

        @with_tree
        def perform(self) -> Any:
            # Perform the transport action using appropriate motions
            NavigateActionDescription(target_location=self.destination).resolve().perform()
            PickUpActionDescription(object_designator=self.box).resolve().perform()
            NavigateActionDescription(target_location=self.destination).resolve().perform()
            PlaceActionDescription(object_designator=self.box, target_location=self.destination).resolve().perform()

        def to_sql(self) -> ORMtransportAction:
            # Convert to ORM representation
            return ORMtransportAction(
                box=self.box,
                destination=self.destination,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            # Insert into DB through ORM class
            orm_action = self.to_sql()
            session.add(orm_action)
            session.commit()
            return orm_action

    def __init__(self, box: ObjectDesignatorDescription, destination: LocationDesignatorDescription, resolver=None):
        super(transportAction, self).__init__(resolver)
        self.box = box
        self.destination = destination

    def ground(self) -> Action:
        return self.Action(self.box.resolve(), self.destination.resolve())

    def __iter__(self):
        yield self.box
        yield self.destination