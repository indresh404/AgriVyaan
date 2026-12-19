import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:flutter/gestures.dart';
import 'package:flutter/material.dart';
import 'package:flutter_dotenv/flutter_dotenv.dart';
import 'package:webview_flutter/webview_flutter.dart';

class StoresScreen extends StatefulWidget {
  const StoresScreen({super.key});

  @override
  State<StoresScreen> createState() => _StoresScreenState();
}

class _StoresScreenState extends State<StoresScreen> {
  late final WebViewController _mapController;
  bool _mapReady = false;
  String? _mapError;

  @override
  void initState() {
    super.initState();
    _mapController = WebViewController()
      ..setJavaScriptMode(JavaScriptMode.unrestricted)
      ..setNavigationDelegate(
        NavigationDelegate(
          onPageFinished: (_) {
            if (mounted) setState(() => _mapReady = true);
          },
          onWebResourceError: (error) {
            if (mounted && error.isForMainFrame == true) {
              setState(() => _mapError = error.description);
            }
          },
        ),
      )
      ..loadHtmlString(_mapHtml());
  }

  String _mapHtml() {
    final styleUrl = dotenv.env['NEXT_PUBLIC_MAP_STYLE_URL']?.trim();
    final safeStyleUrl = jsonEncode(
      styleUrl != null && styleUrl.startsWith('https://')
          ? styleUrl
          : 'https://tiles.openfreemap.org/styles/liberty',
    );
    return '''<!DOCTYPE html>
<html><head><meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1">
<link rel="stylesheet" href="https://unpkg.com/maplibre-gl@4.7.1/dist/maplibre-gl.css">
<script src="https://unpkg.com/maplibre-gl@4.7.1/dist/maplibre-gl.js"></script>
<style>html,body,#map{margin:0;width:100%;height:100%;font-family:Arial,sans-serif}.maplibregl-ctrl-attrib{font-size:9px}</style>
</head><body><div id="map"></div><script>
const map=new maplibregl.Map({container:'map',style:$safeStyleUrl,center:[78.6022,20.7453],zoom:12.5,pitch:48,bearing:-15,antialias:true});
map.addControl(new maplibregl.NavigationControl({showCompass:true}));
map.on('load',()=>{
 const locations=[
  {name:'Agri Input Store',type:'Seeds · Fertilizer',coordinates:[78.6022,20.7453]},
  {name:'Farm Supply Center',type:'Tools · Irrigation',coordinates:[78.625,20.757]},
  {name:'Village Krushi Seva Kendra',type:'Crop protection · Seeds',coordinates:[78.58,20.728]}
 ];
 const features=locations.map(p=>{
  const [lng,lat]=p.coordinates;
  const dLng=0.0012,dLat=0.0009;
  return {type:'Feature',properties:{name:p.name,height:35},geometry:{type:'Polygon',coordinates:[[[lng-dLng,lat-dLat],[lng+dLng,lat-dLat],[lng+dLng,lat+dLat],[lng-dLng,lat+dLat],[lng-dLng,lat-dLat]]]}};
 });
 map.addSource('store-blocks',{type:'geojson',data:{type:'FeatureCollection',features}});
 map.addLayer({id:'store-3d-blocks',type:'fill-extrusion',source:'store-blocks',paint:{'fill-extrusion-color':'#0a66ff','fill-extrusion-height':['get','height'],'fill-extrusion-base':0,'fill-extrusion-opacity':0.88}});
 locations.forEach(place=>{
  const marker=document.createElement('div');marker.style.cssText='width:30px;height:30px;border-radius:50%;background:#0a66ff;border:3px solid white;box-shadow:0 2px 8px #1235;display:grid;place-items:center;color:white;font-size:16px';marker.textContent='⌂';
  new maplibregl.Marker({element:marker}).setLngLat(place.coordinates).setPopup(new maplibregl.Popup({offset:18}).setHTML('<b>'+place.name+'</b><br>'+place.type)).addTo(map);
 });
});
</script></body></html>''';
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: const Color(0xFFF5F8FC),
      appBar: AppBar(
        backgroundColor: Colors.white,
        foregroundColor: const Color(0xFF12325B),
        elevation: 0,
        title: const Text('Stores', style: TextStyle(fontWeight: FontWeight.w800)),
      ),
      body: ListView(
        padding: const EdgeInsets.fromLTRB(16, 8, 16, 28),
        children: [
          const Text('Farm supplies near your fields', style: TextStyle(fontSize: 20, fontWeight: FontWeight.w800, color: Color(0xFF12325B))),
          const SizedBox(height: 4),
          Text('Explore nearby agricultural stores on the map.', style: TextStyle(color: Colors.blueGrey.shade600)),
          const SizedBox(height: 14),
          ClipRRect(
            borderRadius: BorderRadius.circular(20),
            child: SizedBox(
              height: 290,
              child: Stack(fit: StackFit.expand, children: [
                WebViewWidget(
                  controller: _mapController,
                  gestureRecognizers: {
                    Factory<OneSequenceGestureRecognizer>(
                      () => EagerGestureRecognizer(),
                    ),
                  },
                ),
                if (!_mapReady && _mapError == null)
                  const ColoredBox(color: Color(0xFFF0F4F8), child: Center(child: CircularProgressIndicator())),
                if (_mapError != null)
                  ColoredBox(color: const Color(0xFFF0F4F8), child: Center(child: Padding(padding: const EdgeInsets.all(20), child: Text('Map could not load. Check your internet connection.', textAlign: TextAlign.center, style: TextStyle(color: Colors.blueGrey.shade700))))),
              ]),
            ),
          ),
          const SizedBox(height: 12),
          _buildShop('Agri Input Store', 'Seeds · Fertilizer', Icons.storefront_rounded),
          _buildShop('Farm Supply Center', 'Tools · Irrigation', Icons.water_drop_rounded),
          _buildShop('Village Krushi Seva Kendra', 'Crop protection · Seeds', Icons.grass_rounded),
        ],
      ),
    );
  }

  Widget _buildShop(String name, String categories, IconData icon) => Card(
    margin: const EdgeInsets.only(top: 8), elevation: 0,
    shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14), side: BorderSide(color: Colors.blueGrey.shade100)),
    child: ListTile(
      leading: CircleAvatar(backgroundColor: const Color(0xFFEAF2FF), child: Icon(icon, color: const Color(0xFF0A66FF))),
      title: Text(name, style: const TextStyle(fontWeight: FontWeight.w700)),
      subtitle: Text(categories),
      trailing: const Icon(Icons.location_on_outlined, color: Color(0xFF0A66FF)),
    ),
  );
}
