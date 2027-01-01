import java.io.File;
import java.util.Map;
import java.util.TreeMap;
import org.mapsforge.core.model.*;
import org.mapsforge.core.util.MercatorProjection;
import org.mapsforge.map.datastore.*;
import org.mapsforge.map.reader.MapFile;

/** Opens a map with the same reader as the app and counts the signs in it. Fails when it is not a usable map. */
public class Look {
    public static void main(String[] args) throws Exception {
        MapFile map = new MapFile(new File(args[0]));
        System.out.println(args[0] + ": version " + map.getMapFileInfo().fileVersion + ", languages " + map.getMapFileInfo().languagesPreference + ", " + map.getMapFileInfo().boundingBox + ", " + new File(args[0]).length() / 1000000 + " MB");
        BoundingBox all = map.boundingBox();
        byte zoom = 14;
        Map<String, Integer> found = new TreeMap<>();
        int ways = 0;
        int x1 = MercatorProjection.longitudeToTileX(all.minLongitude, zoom), x2 = MercatorProjection.longitudeToTileX(all.maxLongitude, zoom);
        int y1 = MercatorProjection.latitudeToTileY(all.maxLatitude, zoom), y2 = MercatorProjection.latitudeToTileY(all.minLatitude, zoom);
        for (int x = x1; x <= x2; x++) for (int y = y1; y <= y2; y++) {
            MapReadResult r = map.readMapData(new Tile(x * 8, y * 8, (byte) 17, 256), new Tile(x * 8 + 7, y * 8 + 7, (byte) 17, 256)); // at 17 every sign is there
            if (r == null) continue;
            ways += r.ways.size();
            for (PointOfInterest p : r.pointOfInterests) for (Tag t : p.tags)
                if (t.key.matches("highway|barrier|traffic_calming|railway|amenity")) found.merge(t.key + "=" + t.value, 1, Integer::sum);
        }
        for (String sign : "highway=speed_camera barrier=toll_booth barrier=checkpoint traffic_calming=hump traffic_calming=bump traffic_calming=table highway=traffic_signals highway=mini_roundabout railway=level_crossing amenity=fuel amenity=hospital amenity=restaurant amenity=place_of_worship".split(" "))
            System.out.println("  " + sign + " " + found.getOrDefault(sign, 0));
        System.out.println("  ways " + ways);
        if (args.length > 1 && map.getMapFileInfo().languagesPreference == null) throw new IllegalStateException("no English names");
        if (ways < 1000) throw new IllegalStateException("almost empty");
    }
}
