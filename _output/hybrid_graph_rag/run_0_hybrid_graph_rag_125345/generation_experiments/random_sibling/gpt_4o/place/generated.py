# pylint: skip-file
# type: ignore

# Generated: PlaceAction
# Exemplar: DetectAction
# Valid: True

class PlaceAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
        target_location_designator: LocationDesignatorDescription.Location
        """
        
        Object designator loosely describing the object, e.g. only type.
        
        """
        """
        Location designator loosely describing the target location, e.g. only coordinates.
        """
        @with_tree
        def perform(self) -> Any:
            return (
                PlacingMotion(object_type=self.object_designator.type)
                .resolve()
                .perform()
            )

        def to_sql(self) -> Base:
            raise NotImplementedError()

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            raise NotImplementedError()

    def __init__(self, target_location_description: LocationDesignatorDescription, resolver=None):
        super(PlaceAction, self).__init__(resolver)
        self.target_location_description: LocationDesignatorDescription = (
            target_location_description
        )

    def ground(self) -> Action:
        return self.Action(self.place_designator_description.resolve())