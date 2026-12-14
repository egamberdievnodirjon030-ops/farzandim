export interface City {
  id: string;
  name: string;
  lat: number;
  lng: number;
  tz: number;
  region?: string;
}

export const CITIES: City[] = [
  { id: "toshkent", name: "Toshkent", lat: 41.2995, lng: 69.2401, tz: 5 },
  { id: "samarqand", name: "Samarqand", lat: 39.6542, lng: 66.9597, tz: 5 },
  { id: "buxoro", name: "Buxoro", lat: 39.7681, lng: 64.4556, tz: 5 },
  { id: "andijon", name: "Andijon", lat: 40.7821, lng: 72.3442, tz: 5 },
  { id: "namangan", name: "Namangan", lat: 40.9983, lng: 71.6726, tz: 5 },
  { id: "fargona", name: "Farg'ona", lat: 40.3842, lng: 71.7843, tz: 5 },
  { id: "qoqon", name: "Qo'qon", lat: 40.5286, lng: 70.9425, tz: 5 },
  { id: "margilon", name: "Marg'ilon", lat: 40.4711, lng: 71.7247, tz: 5 },
  { id: "qarshi", name: "Qarshi", lat: 38.8606, lng: 65.7891, tz: 5 },
  { id: "shahrisabz", name: "Shahrisabz", lat: 39.0578, lng: 66.8342, tz: 5 },
  { id: "termiz", name: "Termiz", lat: 37.2242, lng: 67.2783, tz: 5 },
  { id: "navoiy", name: "Navoiy", lat: 40.0844, lng: 65.3792, tz: 5 },
  { id: "jizzax", name: "Jizzax", lat: 40.1158, lng: 67.8422, tz: 5 },
  { id: "guliston", name: "Guliston", lat: 40.4897, lng: 68.7842, tz: 5 },
  { id: "chirchiq", name: "Chirchiq", lat: 41.4689, lng: 69.5822, tz: 5 },
  { id: "angren", name: "Angren", lat: 41.0167, lng: 70.1436, tz: 5 },
  { id: "urganch", name: "Urganch", lat: 41.55, lng: 60.6333, tz: 5 },
  { id: "xiva", name: "Xiva", lat: 41.3783, lng: 60.3639, tz: 5 },
  { id: "nukus", name: "Nukus", lat: 42.4531, lng: 59.6103, tz: 5 },
  { id: "makka", name: "Makka", lat: 21.4225, lng: 39.8262, tz: 3, region: "Saudiya Arabistoni" },
  { id: "madina", name: "Madina", lat: 24.4672, lng: 39.6111, tz: 3, region: "Saudiya Arabistoni" },
  { id: "istanbul", name: "Istanbul", lat: 41.0082, lng: 28.9784, tz: 3, region: "Turkiya" },
  { id: "moskva", name: "Moskva", lat: 55.7558, lng: 37.6173, tz: 3, region: "Rossiya" },
  { id: "dubay", name: "Dubay", lat: 25.2048, lng: 55.2708, tz: 4, region: "BAA" },
  { id: "olmaota", name: "Olmaota", lat: 43.2389, lng: 76.8897, tz: 5, region: "Qozog'iston" },
  { id: "bishkek", name: "Bishkek", lat: 42.8746, lng: 74.5698, tz: 6, region: "Qirg'iziston" },
  { id: "dushanbe", name: "Dushanbe", lat: 38.5598, lng: 68.787, tz: 5, region: "Tojikiston" },
  { id: "seul", name: "Seul", lat: 37.5665, lng: 126.978, tz: 9, region: "Janubiy Koreya" },
];
