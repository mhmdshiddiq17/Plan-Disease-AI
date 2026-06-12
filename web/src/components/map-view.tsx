"use client";

import type { ComponentType } from "react";
import { useEffect } from "react";
import { CircleMarker, MapContainer, Popup, TileLayer, useMap } from "react-leaflet";

export type MapPoint = {
  id: string;
  latitude: number;
  longitude: number;
  filename: string;
  plantTypeLabel: string;
  labelDisplay: string;
  confidenceText: string;
  createdAtText: string;
  imageUrl: string | null;
  color: string;
};

export type MapViewProps = {
  points: MapPoint[];
  center: [number, number];
  zoom: number;
};

function AutoZoomToPoints({ points }: { points: MapPoint[] }) {
  const map = useMap();

  useEffect(() => {
    if (points.length === 0) return;

    if (points.length === 1) {
      const point = points[0];
      map.setView([point.latitude, point.longitude], 17, { animate: false });
      return;
    }

    const bounds = points.map(
      (point) => [point.latitude, point.longitude] as [number, number]
    );
    map.fitBounds(bounds as never, { padding: [32, 32], maxZoom: 17, animate: false });
  }, [map, points]);

  return null;
}

function EnableMapGestures() {
  const map = useMap();

  useEffect(() => {
    map.scrollWheelZoom.enable();
    map.touchZoom.enable();
    map.doubleClickZoom.enable();
    map.boxZoom.enable();
    map.keyboard.enable();
  }, [map]);

  return null;
}

export default function MapView({ points, center, zoom }: MapViewProps) {
  // react-leaflet v5 type untuk center/zoom lebih ketat, namun properti ini tetap dibutuhkan saat inisialisasi map.
  const MapContainerCompat = MapContainer as unknown as ComponentType<Record<string, unknown>>;
  const TileLayerCompat = TileLayer as unknown as ComponentType<Record<string, unknown>>;
  const CircleMarkerCompat = CircleMarker as unknown as ComponentType<Record<string, unknown>>;
  const PopupCompat = Popup as unknown as ComponentType<Record<string, unknown>>;

  return (
    <MapContainerCompat
      center={center}
      zoom={zoom}
      scrollWheelZoom
      touchZoom
      doubleClickZoom
      dragging
      className="h-[360px] w-full"
    >
      <EnableMapGestures />
      <AutoZoomToPoints points={points} />

      <TileLayerCompat
        attribution='Kawasan Sentra Produksi Pangan - PT Agrinas Pangan Nusantara'
        url="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"
        maxZoom={20}
      />

      {points.map((point) => (
        <CircleMarkerCompat
          key={point.id}
          center={[point.latitude, point.longitude]}
          radius={10}
          pathOptions={{
            color: point.color,
            fillColor: point.color,
            fillOpacity: 0.75,
            weight: 2,
          }}
        >
          <PopupCompat>
            <div className="space-y-1 text-[12px] leading-[1.35] text-[var(--color-graphite-black)]">
              <p className="font-semibold">{point.filename}</p>
              <p>{point.plantTypeLabel}</p>
              <p>Hasil: {point.labelDisplay}</p>
              <p>Confidence: {point.confidenceText}</p>
              <p>Waktu: {point.createdAtText}</p>
              <p>
                Lokasi: {point.latitude}, {point.longitude}
              </p>
              {point.imageUrl && (
                <a
                  href={point.imageUrl}
                  target="_blank"
                  rel="noreferrer"
                  className="font-medium text-[#324994] underline"
                >
                  Buka gambar
                </a>
              )}
            </div>
          </PopupCompat>
        </CircleMarkerCompat>
      ))}
    </MapContainerCompat>
  );
}
