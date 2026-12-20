import visual.components.base_object as b_object
import visual.display
from countries.cities.base_city import City
from countries.areas.base_area import Area
from hints.colors.lite import lite
from countries.country import Country

CITY_SIZE_EXPAND = 3.0
HOVER_PADDING = 2.0


class VisualObjectCity(b_object.BaseObject):
    def __init__(self, x1, y1, x2, y2,
                 city: City, area: Area, country: Country,
                 tag, display: visual.display.Display, name="NULL"):
        super().__init__(tag, display)
        cx = (x1 + x2) / 2.0
        cy = (y1 + y2) / 2.0
        half_w = max((x2 - x1) / 2.0 + CITY_SIZE_EXPAND, 4.0)
        half_h = max((y2 - y1) / 2.0 + CITY_SIZE_EXPAND, 4.0)

        self.x1 = cx - half_w
        self.y1 = cy - half_h
        self.x2 = cx + half_w
        self.y2 = cy + half_h

        self.name = name
        self.city: City = city
        self.area: Area = area
        self.country: Country = country
        self.color = area.color

        self.into_mouse = False
        self.on = False

        self._create()

    def disable(self):
        self.on = False

    def _create(self):
        self.display.create_circle(
            self.x1, self.y1, self.x2, self.y2,
            color=self.color, outline="black", tag=self.object_id
        )

    def display_object(self):
        if self.into_mouse:
            self.display.recolor(lite(self.area.color, 66), self.object_id)
        else:
            self.display.recolor(self.color, self.object_id)

    def mouse_into_object(self, mx, my):
        self.into_mouse = (
            self.x1 - HOVER_PADDING <= mx <= self.x2 + HOVER_PADDING
            and self.y1 - HOVER_PADDING <= my <= self.y2 + HOVER_PADDING
        )
        return self.into_mouse

    def mouse_clicked_object(self):
        self.on = self.into_mouse and not self.on
        return self.on

    def delete(self):
        self.display.delete(self.object_id)

    def hide(self):
        self.display.hide(self.object_id)

    def show(self):
        self.display.show(self.object_id)