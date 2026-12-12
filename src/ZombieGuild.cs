using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Reflection;
using System.Security.Cryptography;
using BepInEx;
using BepInEx.Configuration;
using UnityEngine;

namespace GK2.ZombieGuild
{
    // Read-only dashboard. No Harmony hooks, no AI calls, no save changes.
    [BepInPlugin("pl.gk2.zombieguild", "Gildia Zombiaków", "0.1.3")]
    public sealed class Plugin : BaseUnityPlugin
    {
        private const string ExpectedSha = "7f8170ceee77ca3750aae1532a989f696742ecccb16491090dffb3f52099dfa4";
        private const BindingFlags Members = BindingFlags.Public | BindingFlags.NonPublic |
            BindingFlags.Instance | BindingFlags.Static | BindingFlags.DeclaredOnly;
        private ConfigEntry<bool> guildEnabled;
        private ConfigEntry<KeyCode> hotkey;
        private bool ready, open, oldInput = true, idleOnly, details;
        private float nextRefresh;
        private Vector2 scroll;
        private WorldData displayWorld;
        private string displayScene, message = "";
        private int unresolved;
        private MethodInfo getZombie, localizeName;
        private Type systemType, zombieType, guidType;
        private readonly List<Row> rows = new List<Row>();
        private readonly HashSet<string> reported = new HashSet<string>();

        private enum Activity { Idle, Moving, Assigned, Working, Blocked, NotIdle, Unknown }
        private sealed class Row
        {
            public string Id, Name, RawName, NameSource, Role, Location, Station, Level, NativeState, Reason;
            public Activity Status;
        }

        private void Awake()
        {
            guildEnabled = Config.Bind("General", "Enabled", true, "Enable the read-only F7 dashboard.");
            hotkey = Config.Bind("General", "OpenKey", KeyCode.F7, "Open/close Zombie Guild.");
            try {
                string dll = Path.Combine(Application.dataPath, "Managed", "Assembly-CSharp.dll");
                using (var sha = SHA256.Create())
                using (var stream = File.OpenRead(dll)) {
                    string actual = BitConverter.ToString(sha.ComputeHash(stream)).Replace("-", "").ToLowerInvariant();
                    if (actual != ExpectedSha) throw new InvalidOperationException("Unsupported Assembly-CSharp SHA-256: " + actual);
                }
                Assembly game = typeof(MainGame).Assembly;
                systemType = game.GetType("ZombieSystemData", true);
                zombieType = game.GetType("ZombieWgoData", true);
                guidType = game.GetType("SGuid", true);
                getZombie = systemType.GetMethod("GetZombie", BindingFlags.Public | BindingFlags.NonPublic |
                    BindingFlags.Instance, null, new[] {guidType}, null);
                if (getZombie == null || getZombie.ReturnType != zombieType ||
                    FindMember(systemType, "zombieOnSceneWgoIds") == null ||
                    FindMember(typeof(MainGame), "ZombieSystemData") == null)
                    throw new MissingMemberException("ZombieSystemData registry API");
                ready = true;
                Logger.LogInfo("Gildia Zombiaków 0.1.3 alpha: F7, read-only, registry validated.");
            } catch (Exception ex) {
                ready = false;
                message = "Niezgodna wersja gry lub API rejestru. Sprawdź log.";
                Logger.LogError(ex);
            }
        }

        private static MemberInfo FindMember(Type type, string name)
        {
            for (Type t = type; t != null; t = t.BaseType) {
                var p = t.GetProperty(name, Members);
                if (p != null && p.GetIndexParameters().Length == 0 && p.GetGetMethod(true) != null) return p;
                var f = t.GetField(name, Members);
                if (f != null) return f;
            }
            return null;
        }

        private static object Read(object target, string name)
        {
            if (target == null) return null;
            Type type = target as Type ?? target.GetType();
            object instance = target is Type ? null : target;
            MemberInfo m = FindMember(type, name);
            var p = m as PropertyInfo;
            if (p != null && (instance != null || p.GetGetMethod(true).IsStatic))
                return p.GetValue(p.GetGetMethod(true).IsStatic ? null : instance, null);
            var f = m as FieldInfo;
            if (f != null && (instance != null || f.IsStatic)) return f.GetValue(f.IsStatic ? null : instance);
            return null;
        }

        private void WarnOnce(string key, string value)
        {
            if (reported.Add(key)) Logger.LogWarning(value);
        }

        private object Optional(object target, string name)
        {
            try { return Read(target, name); }
            catch (Exception ex) {
                WarnOnce("read:" + (target == null ? "" : target.GetType().FullName) + ":" + name,
                    "Gildia Zombiaków: optional read " + name + " failed: " + ex.Message);
                return null;
            }
        }

        private static string Text(object o)
        {
            return o == null ? "" : Convert.ToString(o, CultureInfo.InvariantCulture);
        }

        private static bool? Flag(object value)
        {
            return value is bool ? (bool?)value : null;
        }

        private bool TrySession(out WorldData world, out PlayerData player)
        {
            world = null; player = null;
            if (!ready || MainGame.Instance == null || MainGame.Instance.gameState.ToString() != "InGame") return false;
            if (LazyNetwork.IsInitialized) {
                var net = LazyNetwork.NetworkManager;
                if (net == null || net.IsCoopGame) return false;
            }
            var save = MainGame.Instance.GameSave;
            player = MainGame.PlayerData;
            if (save == null || player == null || String.IsNullOrEmpty(player.currentGameSceneId)) return false;
            world = save.WorldData;
            return world != null;
        }

        private static readonly Dictionary<string,string> Names = new Dictionary<string,string>(StringComparer.OrdinalIgnoreCase) {
            {"conveyor","Fabryka"}, {"conveyor_storage","Magazyn przenośników"},
            {"alchemy_lab","Laboratorium alchemiczne"}, {"astrologer_tower","Wieża astrologa"},
            {"basement_writing","Piwnica – pisarstwo"}, {"bathhouse","Łaźnia"},
            {"carrier","Tragarze"}, {"church","Kościół"}, {"garden","Ogród"},
            {"graveyard","Cmentarz"}, {"home","Dom"}, {"mine","Kopalnia"},
            {"morgue","Kostnica"}, {"warehouse","Magazyn"}, {"warehouse_cellar","Piwnica magazynu"},
            {"porter_station_conveyor_storage","Stacja tragarzy fabryki"},
            {"vineyard_basement","Piwnica winnicy"}, {"yard","Podwórze"},
            {"zombie_supplier_station","Stacja dostawcy"}, {"zombie_supplier_station_mini","Mała stacja dostawcy"}, {"millstone","Kamień młyński"}
        };

        private static string Friendly(string id)
        {
            if (String.IsNullOrEmpty(id)) return "Nieznane";
            string label;
            if (Names.TryGetValue(id, out label)) return label;
            label = id.Replace('_',' ').Replace('-',' ').Trim();
            return label.Length == 0 ? id : Char.ToUpper(label[0], CultureInfo.CurrentCulture) + label.Substring(1);
        }

        private static string RoleName(string role)
        {
            switch (role) {
                case "Caretaker": return "Dostawca";
                case "Porter": return "Tragarz";
                case "Gardener": return "Ogrodnik";
                case "Fisher": return "Rybak";
                case "Crafter": return "Rzemieślnik";
                default: return Friendly(role);
            }
        }

        private static readonly string[] GivenNameMembers = {
            "ZombieName", "zombieName", "CustomZombieName", "customZombieName",
            "ZombieCustomName", "zombieCustomName", "GivenName", "givenName",
            "CustomName", "customName", "AssignedName", "assignedName",
            "PersonalName", "personalName", "ResurrectionName", "resurrectionName"
        };
        private static readonly string[] ZombieDataMembers = {
            "ZombieData", "zombieData", "ZombieInfo", "zombieInfo", "ZombieItem", "zombieItem",
            "ZombieStats", "zombieStats", "ZombieProperties", "zombieProperties",
            "CorpseData", "corpseData"
        };

        private static bool LooksLikePersonalName(string name, string id, string role, string defId)
        {
            if (String.IsNullOrWhiteSpace(name) || name.Length > 200 ||
                String.Equals(name,id,StringComparison.OrdinalIgnoreCase) ||
                String.Equals(name,role,StringComparison.OrdinalIgnoreCase) ||
                String.Equals(name,defId,StringComparison.OrdinalIgnoreCase)) return false;
            switch (name.ToLowerInvariant()) {
                case "zombie": case "zombiak": case "zombies": case "zombiewgodata": return false;
            }
            foreach (char c in name) if (Char.IsControl(c)) return false;
            return true;
        }

        private string CandidateName(object target, string member, string id, string role, string defId)
        {
            string value = Optional(target,member) as string;
            return LooksLikePersonalName(value,id,role,defId) ? value.Trim() : null;
        }

        private string NameOf(object zombie, string id, string role, out string source)
        {
            string defId = Text(Optional(zombie,"id"));
            foreach (string member in GivenNameMembers) {
                string name = CandidateName(zombie,member,id,role,defId);
                if (name != null) { source = member; return name; }
            }
            foreach (string path in ZombieDataMembers) {
                object data = Optional(zombie,path);
                if (data == null || data is string || System.Object.ReferenceEquals(data,zombie)) continue;
                foreach (string member in GivenNameMembers) {
                    string name = CandidateName(data,member,id,role,defId);
                    if (name != null) { source = path+"."+member; return name; }
                }
                // Bare Name is only a candidate in a dedicated zombie record.
                // Do not display a generic corpse/item/WGO definition name.
                if (data.GetType().Name.IndexOf("Zombie",StringComparison.OrdinalIgnoreCase)>=0) {
                    foreach (string member in new[] {"Name","name"}) {
                        string name = CandidateName(data,member,id,role,defId);
                        if (name != null) { source = path+"."+member; return name; }
                    }
                }
            }
            foreach (string member in new[] {"Name","name"}) {
                MemberInfo m = FindMember(zombie.GetType(),member);
                if (m == null || m.DeclaringType.Name.IndexOf("Zombie",StringComparison.OrdinalIgnoreCase)<0) continue;
                string name = CandidateName(zombie,member,id,role,defId);
                if (name != null) { source = member; return name; }
            }
            source = ""; return null;
        }

        private bool localeSearched;
        private string ResolveName(string raw)
        {
            if (String.IsNullOrEmpty(raw)) return null;
            if (!raw.StartsWith("zombie_name_",StringComparison.OrdinalIgnoreCase)) return raw;
            try {
                if (!localeSearched) {
                    localeSearched=true;
                    foreach (Assembly loaded in AppDomain.CurrentDomain.GetAssemblies()) {
                        Type locale = loaded.GetType("LazyBearTechnology.LLBase",false);
                        if (locale == null) continue;
                        localizeName = locale.GetMethod("L",BindingFlags.Public | BindingFlags.NonPublic |
                            BindingFlags.Static,null,new[] {typeof(string)},null);
                        if (localizeName != null && localizeName.ReturnType == typeof(string)) break;
                        localizeName = null;
                    }
                }
                string translated = localizeName == null ? null : localizeName.Invoke(null,new object[] {raw}) as string;
                if (!String.IsNullOrWhiteSpace(translated) && translated.Length <= 200 &&
                    translated.IndexOf(raw,StringComparison.OrdinalIgnoreCase)<0 &&
                    !translated.StartsWith("zombie_name_",StringComparison.OrdinalIgnoreCase)) {
                    foreach (char c in translated) if (Char.IsControl(c)) return null;
                    return translated;
                }
            } catch (Exception ex) { WarnOnce("name-localize","Zombie Guild name localization: "+ex.Message); }
            return null;
        }

        private string LevelOf(object zombie)
        {
            // Explicit level members only. Efficiency, quality and item count
            // are NOT levels and must never be shown as one.
            foreach (string member in new[] {"ZombieLevel", "zombieLevel", "Level", "level"}) {
                object value = Optional(zombie, member);
                if (value == null) continue;
                Type t = value.GetType();
                if (t.IsEnum) return Text(value);
                if (value is byte || value is sbyte || value is short || value is ushort ||
                    value is int || value is uint || value is long || value is ulong) {
                    if (Convert.ToDecimal(value, CultureInfo.InvariantCulture) >= 0) return Text(value);
                }
            }
            return "—";
        }

        private string RoleState(object zombie, string role)
        {
            if (String.IsNullOrEmpty(role)) return "";
            foreach (string member in new[] {role + "State", Char.ToLowerInvariant(role[0]) + role.Substring(1) + "State"}) {
                object v = Optional(zombie, member);
                if (v != null && v.GetType().IsEnum) return Text(v);
            }
            return "";
        }

        private Activity ActivityOf(object zombie, string role, string state, out string reason)
        {
            bool? moving = Flag(Optional(Optional(zombie, "MovementComponent"), "IsMoving"));
            bool? order = role == "Caretaker" ? Flag(Optional(zombie, "HasCaretakerExecutingOrder")) : null;
            bool? idle = Flag(Optional(zombie, "IsIdle"));
            bool? working = Flag(Optional(zombie, "IsWorking"));
            switch (state) {
                case "FailedToFindPath": case "WaitingForItems": case "WaitingForOutput":
                case "Blocked": case "Paused":
                    reason = "Natywny stan wstrzymania"; return Activity.Blocked;
            }
            if (moving == true) { reason = "MovementComponent.IsMoving"; return Activity.Moving; }
            if (working == true) { reason = "IsWorking"; return Activity.Working; }
            if (order == true) { reason = "Ma aktywne zlecenie dostawcy"; return Activity.Assigned; }
            switch (state) {
                case "GoToInventoryToPickUpOrderItem": case "PickingUpOrderItemFromInventory":
                    reason = "Natywny stan realizacji zlecenia"; return Activity.Working;
                case "Idle": case "WaitingForOrder": case "WaitForOrder":
                case "WaitingForTask": case "WaitForTask":
                    reason = "Natywny stan oczekiwania"; return Activity.Idle;
            }
            if (idle == true) { reason = "IsIdle"; return Activity.Idle; }
            if (idle == false) { reason = "IsIdle = false"; return Activity.NotIdle; }
            // Native caretaker order flag plus confirmed lack of movement.
            // Unknown roles or missing movement information are NOT idle.
            if (role == "Caretaker" && order == false && moving == false) {
                reason = "Brak zlecenia i ruchu"; return Activity.Idle;
            }
            reason = "Brak jednoznacznego stanu pracy"; return Activity.Unknown;
        }

        private void Diagnose(object z, string role, Row row)
        {
            string key = "schema:" + role;
            if (!reported.Add(key)) return;
            var names = new List<string>();
            for (Type t = z.GetType(); t != null && t != typeof(object); t = t.BaseType) {
                foreach (MemberInfo m in t.GetMembers(Members)) {
                    if (!(m is FieldInfo) && !(m is PropertyInfo)) continue;
                    string n = m.Name.ToLowerInvariant();
                    if (n.Contains("level") || n.Contains("state") || n.Contains("idle") ||
                        n.Contains("work") || n.Contains("zombie") || n.Contains("quality") ||
                        n.Contains("efficien") || n.Contains("order") || n.Contains("name"))
                        names.Add(t.Name + "." + m.Name);
                }
            }
            foreach (string path in ZombieDataMembers) {
                object data = Optional(z,path);
                if (data == null || data is string || System.Object.ReferenceEquals(data,z)) continue;
                for (Type t = data.GetType(); t != null && t != typeof(object); t = t.BaseType)
                    foreach (MemberInfo m in t.GetMembers(Members))
                        if ((m is FieldInfo || m is PropertyInfo) &&
                            m.Name.IndexOf("name",StringComparison.OrdinalIgnoreCase)>=0)
                            names.Add(path+"."+t.Name+"."+m.Name);
            }
            Logger.LogInfo("ZombieGuild diagnostic role=" + role + "; level=" + row.Level +
                "; state=" + row.NativeState + "; nameSource=" +
                (String.IsNullOrEmpty(row.NameSource) ? "unresolved" : row.NameSource) +
                "; members=" + String.Join(", ", names.ToArray()));
        }

        private Row Describe(object zombie, string id, string playerScene)
        {
            string role = Text(Optional(zombie, "ZombieType"));
            object zone = Optional(zombie, "WorldZoneData");
            object station = Optional(zombie, "AttachedWgoData");
            string world = Text(Optional(zombie, "WorldId"));
            string zoneId = Text(Optional(zone, "id"));
            string stationId = Text(Optional(station, "id"));
            string location = Friendly(zoneId);
            if (!String.IsNullOrEmpty(world))
                location += " / " + world + (world == playerScene ? " [ta mapa]" : "");
            object position = Optional(zombie, "Position");
            if (position is Vector3) {
                Vector3 p = (Vector3)position;
                location += String.Format(CultureInfo.InvariantCulture, "  ({0:0}, {1:0})", p.x, p.z);
            }
            string state = RoleState(zombie, role);
            string reason;
            Activity activity = ActivityOf(zombie, role, state, out reason);
            string nameSource;
            string rawName = NameOf(zombie,id,role,out nameSource);
            string name = ResolveName(rawName);
            var row = new Row { Id = id, Name = name, RawName = rawName, NameSource = nameSource, Role = RoleName(role), Location = location,
                Station = String.IsNullOrEmpty(stationId) ? "—" : Friendly(stationId),
                Level = LevelOf(zombie), NativeState = state, Status = activity, Reason = reason };
            Diagnose(zombie, role, row);
            return row;
        }

        private void Refresh(WorldData world, PlayerData player)
        {
            nextRefresh = Time.realtimeSinceStartup + 2f;
            displayWorld = null; rows.Clear(); unresolved = 0;
            object system = Read(typeof(MainGame), "ZombieSystemData");
            if (system == null || !systemType.IsInstanceOfType(system)) throw new InvalidOperationException("Zombie system unavailable.");
            var ids = Read(system, "zombieOnSceneWgoIds") as IEnumerable;
            if (ids == null) throw new InvalidOperationException("Zombie registry unavailable.");
            var seen = new HashSet<string>(StringComparer.Ordinal);
            var result = new List<Row>();
            foreach (object guid in ids) {
                if (guid == null || !guidType.IsInstanceOfType(guid)) { unresolved++; continue; }
                try {
                    string id = Text(Read(guid, "Id"));
                    if (String.IsNullOrEmpty(id)) { unresolved++; continue; }
                    if (!seen.Add(id)) continue;
                    object zombie = getZombie.Invoke(system, new[] {guid});
                    if (zombie == null || !zombieType.IsInstanceOfType(zombie)) { unresolved++; continue; }
                    if (Flag(Optional(zombie, "isTempObject")) == true) continue;
                    result.Add(Describe(zombie, id, player.currentGameSceneId));
                } catch (Exception ex) {
                    unresolved++;
                    WarnOnce("row:" + ex.GetType().Name + ":" + ex.Message, "ZombieGuild row unavailable: " + ex);
                }
            }
            result.Sort(delegate(Row a, Row b) {
                int cmp = (a.Status == Activity.Idle ? 0 : 1).CompareTo(b.Status == Activity.Idle ? 0 : 1);
                if (cmp != 0) return cmp;
                cmp = StringComparer.CurrentCultureIgnoreCase.Compare(a.Location,b.Location);
                if (cmp != 0) return cmp;
                cmp = StringComparer.CurrentCultureIgnoreCase.Compare(a.Name,b.Name);
                return cmp != 0 ? cmp : StringComparer.Ordinal.Compare(a.Id,b.Id);
            });
            rows.AddRange(result);
            displayWorld = world;
            displayScene = player.currentGameSceneId;
            message = "";
        }

        private bool HotkeyPressed()
        {
            if (oldInput) {
                try { if (Input.GetKeyDown(hotkey.Value)) return true; }
                catch { oldInput = false; }
            }
            try {
                Type keyboard = Type.GetType("UnityEngine.InputSystem.Keyboard, Unity.InputSystem");
                if (keyboard == null) return false;
                object current = Optional(keyboard, "current");
                object key = Optional(current, hotkey.Value.ToString().ToLowerInvariant() + "Key");
                return Flag(Optional(key, "wasPressedThisFrame")) == true;
            } catch { return false; }
        }

        private void Update()
        {
            if (!guildEnabled.Value) { open = false; rows.Clear(); displayWorld = null; return; }
            if (HotkeyPressed()) { open = !open; nextRefresh = 0f; scroll = Vector2.zero; }
            if (!open) return;
            try {
                WorldData world; PlayerData player;
                if (!TrySession(out world, out player)) { rows.Clear(); displayWorld = null; return; }
                if (Time.realtimeSinceStartup >= nextRefresh ||
                    (displayWorld != null && (!ReferenceEquals(displayWorld, world) || displayScene != player.currentGameSceneId)))
                    Refresh(world, player);
            } catch (Exception ex) {
                nextRefresh = Time.realtimeSinceStartup + 2f;
                rows.Clear(); displayWorld = null;
                message = "Nie udało się odczytać rejestru. Sprawdź log.";
                WarnOnce("refresh:" + ex.GetType().Name + ":" + ex.Message, "ZombieGuild registry: " + ex);
            }
        }

        private static string StatusName(Activity a)
        {
            switch (a) {
                case Activity.Idle: return "BEZCZYNNY";
                case Activity.Moving: return "W drodze";
                case Activity.Assigned: return "Ma zadanie";
                case Activity.Working: return "Pracuje";
                case Activity.Blocked: return "Wstrzymany";
                case Activity.NotIdle: return "Nie jest bezczynny";
                default: return "Nieustalony";
            }
        }

        // Actual interactive skin. Cropped, palette-indexed illustrations from
        // the approved mock-up are embedded, not a static screenshot.
        private static readonly Dictionary<string,string> IconData = new Dictionary<string,string> {
            {"caretaker","GKiheY6FZXtwU25gR2pTOlhOOVFCMUI0JjMnHColHyoiHicjHiYhHiceGiMdGiIZFWRUM0MzMzRDMjNFWEfa////7u3+3az/dn3szu2q3//9qqzu596rvMrdhmZ6qczM1q7Lu7/1IRATj8zMpd7Mu69REAAQGOzL1d7Ly+giEAAAA/m75Y7Ly/gyIQAREZm79Y7Myu1TEgABAHuc9Y6syuplIQISEl6c9oyqrNMlE0FyQIua1t6qrKVlETBQIW6Z0t7Lqsg1MBQQE1+6046rqr3pVCABEv7K9Iybq57JUiETNvrK9YyqmefVdhJDN+mZ9Y7K7UJTOHMQF6mZ9a/PchIkNY93eZmZ9o7JEBJBJWh4U/vM9o7YABMTBldmUt7O947pIRYjVXd2Y97M54/2ESchImhlhG/u5lj3MlczM0dmc1h/ZoZEZDRERDNFRERGaA=="},
            {"porter","GKqjeoZ+Xm9kTGNVPF1GM0xBL0U0JTkxJTQpHywiHCciHycfHSQhHSEdGh8YExoYEyaIiIeIiIiIiIiJZUn93/3d3//dzd3epo66qrvN6Hi9qbqq1467u9vnMhEl65qq1n6rqtlkEQABF7qs5n6rusgkMAAAAZus9o68rNYzQQAAEF2s9W/MzMZVQQAAEV2q9H7MrImYIQABECqq1W6sqtc5IRMzIkqp1G6qquU1MWAxEC+p1G6qqrglMBIgAx2p1G6qqq5XUQEAAT2q1o6qqqvuYyABEXuq1n+sqqvndCFnaIus9m/MquhiPmVBJuus9m7K3iMyFOlEZuuq9m7NgSJSIl7ov+vK1m7cIAMlAmbI1d3M1m/NIAIjInengn2s1o+tIRMyVWx4c22q11n4IRdBIjhXpT6slVRVMiVDMjU0VDVXVbZFRENFQzMzREM1aQ=="},
            {"gardener","GL2ia5qCVottQ25jSWhPNFRJNFY/LEU7KzcrHiwkHCYjHiQgHCYeGCAdGSEYEhkUETPIiYiIie7JiImclVz7vd3f6FaP3dy92H6qqryEIAASyrqquW6qqpQhEAABbaqquG6amoRCEAACKP7s2H6ZmZRCIhERISIkjm6ZnMZkIgAAAiRHnm6pv4ZBAAJGd8yf/G6ulCISRnMzMTzd3G7GIkaflxMzM0nd2T5kacxWc2AlEh+s2U7O68lXUCIgAxjauG+qqpxzUwEQARjaqE+rqrvMdTAAEI+7uW+7qqrZczETNM7buW67uuyIWFERE+y7vG6tv4c1FZgxFey73G6r1RNRM3797Kq73H69kQEzE3ephZqr3n6+cAJDMYeHg32r3X++URNRV1eVdV2b3lj/UxeTMzWHl1//53VnVDRjMzNEZEZnZOhVZmVWVERGZmZmeA=="},
            {"fisher","GKegdYN0VnhXQl5RPF5DMmI3L0o9LUEwJTMkHiciHy8cGCceGCQhHiIdGiAYFBoTDxS7u7uov+/Zu97ug2rt3dzNuIiu3d3d6H+cmZ22IiIlncnM2n/dmbpSIiJVW9nJ2G/MmbUlUiJVV6mZ227MnHVVUiVVd4uZ207MnXWnVXIQAX6ZyE/dnYiFdwAAAD+ZyG/MnqqKcQAAEBjJmE+cpqsmYRRDIj2Zmj+dd+cSYGATAR+Zmk+eiu5jMAIgAhbJm06YV6+TMwAAATuZm064d+3vYzAAAH6Zm0/diOrodBAmJoubnk/M3NpnF2QyEouZ3k/Nv3IhEY6EeOmZy27Z8gEhEja67umZy27eYAEjAUeIpm6cu27fMAAxMXd2hD+cm2/OMQExNkimZj7Jnjj/MRZxEiZ2aD3u5nRmQiNCIiRCRCRGZvdmdlVFZEREZmRGeA=="},
            {"crafter","GKigd4V5XHRaRGFTPWFENE9BMVA1J0EzJjsnHjAjGyghHSMfHCYcGSUXEx8aFhwUESOIiJmZnKqZmImapTn+7M7/yIjfzczu6W+7yslkRERGfcy7v1+7y5QiJEREZ4y7vj7My3QiIkeIiG3rvk6s7WRCI1ERM5errk2sl1ZmSBAAAVerrT+r2GZGVxAAABh6rz+rhmR4kwAAEBeark2ul2clcRRTEy2cri2ulmc1UFECAx2Mrj3MmIlTUQIgAhWbrk2uyYjHgwAAET6urj+syImdkjAAEV/srD/K78ndVxFYSJ6rvk27vt/YJ1V0Jdy6vk2rrnNSMnyGidqqvk268gIiE1edmfqqrk2+sAAiEDeVVzyrvk2+oQAxMVd3hS+rvm++UQFxFCWFVTyqv0fvUROiERJ1XCn+93NVMiNCIiIiRCRUZPh2ZWZmd2VWd3VmeQ=="},
            {"factory","GJuCaIRqVHpeSG5ZR2ZPPldKOks7LjswJjIpJi8oJi4pJy4nJSwoJi0lJCklIigfGs3My73d3MqtYxE/mtzbm7u7uu/1AAEV2t3bu7u5r3X0ABITut3d27u51QAAABEV2ru7u7uecAABEiI4uru7u7u/MAERF2aNmbu7qrn3ATZUb//rmbma7u3/Jnze7M7dubm/d5z2NtqszN7duZmPEF30A/rMzM27mZmPQWz1BPrMzMyZu5mPIGzVBPzMzKqZu5mdEG2EE/7uyqm4mZmvIV6BIozuyteImZmXIT+BEo9gb2BtiYn3Ej+BEYYAdhFtiI5lM0dSIWAiESJvnMYBAAABIWISIiIX7NYjQzNEMmNFI0M47NYSZjNm82T/FvU9ytYTI0NEQmRlNFQ4yvckRERERGVEVDQ42nUiIjMzIiRFVVQ22mVlVVVlVVeHd3Zm6g=="},
            {"mine","GJ2AaI1oSnxaPmNVSllIPE89L0Q4L0AyKTwsIjEqJi4oJi0nJSwiHCIeHBoYGBoVFaqqmZqbzJMzbImZmaqqqZvMURAAAYm5maqqqc1oEAAAADdsmaqqm5MFMQAAAEEW2bu6yTACACNBAAITzLu8YxEjFUM0RBQiNqu8M0ZkWGZ4jIeFI6q/ZHEhERERERIUdKnWVnEiEREREiEjhKxgBcd4V3eIV3h5c6xBNcdn++7/yMV8U7lDRMIXnP7d13EYdK5kVHEY7//u7fEFZNZGRlEs/+7u7vICdLM2OUEt7u7u/vUCxcRUTSFe3u7v/vgShcVkWyJe3u7u7vgheERnn1J+3u7+7uwifFZoQ4We7d3d3exCh5XHACjNyXd3e99WaDNFMzP+lmRGmZ2TA2m0Z8SWVDRDM0+TM6mszdyWeXg2dmm7vJmauqqru7p7qpmZuw=="},
            {"garden","GIuYPHWBLXNlM1RdIGRJLFg7JURHHT83HDstIy8rJiwqHysoIywnJCknIysiHCEeGMzMzMzMzJmZmZzfyczNzMzMzJmZnfp2vd3dyczLvJmZ9iAAqd3bvd2Zu5mPIAMQqd27p5r/nJniATMBqczaAAAm/KqgAzED6czKADEAK58QMwEG2cyfMBEwA78gMREvmcyecREzMK8jMQB+mcq78hADYW9jEBbq7bu72jETNj+jM27+d7u936MREW83rq9gAcvL3f9mZ24+maMAM8vM3cndv6ZunPEWEczMy8mZmfNvnPNjE8zMu53qzPY/7uMQE8ycnPeOZ6ROf3Zmas7n7zI3ZudYbmfu7vhCchJnd3d3eFdVRYQiRTV3dyIkd45UV1VXWIVSJCIiREVVeJmohSRUJCRCQiREd5hCRFQkRCJFVUVVRMhFWHdVVVVHV1dYiA=="},
            {"dock","GIxmRV1kZmxNM0VMT15BKkw7KzlARDI3OEQuITAtLC0qKiwoJycrLS0mISEjJCMdHN3bv7q7u7u7ur2d29u91F27u7u7urv4Xbu/AALsvdu7u58gALu/QAjpvbuqmZtAAru/Ukj9//////+CJLu/Uk2ERCJEREWCJLu/Uk2EQiIiJEiCJLu/hE9SIAAAAijSJLuZUo1CIgAAAkXUJbuvUEUgAAAAAACEJLuvhV2IiIiFiFiCRbuvhF/////////SRauvhF/+7u//7u70Je7OlF/MzM7u7u70JWdudV8zzMzOzMzUJXfJtY9mfHfMx87UKGcxExERETMzZ+FoiHbHERFzMTZmY2YREZZ3zOw3djEzNjxzN3M2EzEREWdjNmN+7ru+cRNnMRMREXyTM6pjN3ZjPHN3dmNuzrqpmZwzM2ZmyWMzmrvu6neuk2M2qu7quw=="},
            {"workshop","GJB9bHJlWmtRPFJDODsuJDEqJi4pJSspJjAmJC0mIyomJCokIishGiIgHCUbFR0XEnd3dna8JOVmaGVWeXd2apbxAF1WWFv7ZXd2lV8AEATlhbQE+3ZrUEEBERBOVdMBQ3aJkxAhERFeWFxBAGaI8QIRERXlVViREXZvEBEREY9VVU4hM2XxAhERHvhVZfMBM18QIRERxOtafSATjF8wEREYQizX3QFOiGv0ERGfwgLPMUNNVWW+MRz91CAzAk6VVmZZ40/KXkNCNMlVVmZlbtuWVeMTTrVVVplmZWmWWyAkxMxZl6qWaIh24xJMQyTHp7u6aIh+MCTOQwFNZqu6lnbiIk7u9CAE1au6d34gI/+33kIBTKqqd9ICPPu7ncQgE6qqfSAjTruZm8xCArqqrcM86qpmiXvjLKqqqvzPt6pmaKbYy6qqq77puqp2aGmcyw=="},
            {"skull","GMmmeKOCW4ptUHZdSGRMO1Y/LkI2LjcyKjkuKDYoISoqHygkHSodGCAbFx8SERMNC7u6qVQhEAERFJd3qru7tSI0aZUhAVx6q7u6Qibe///pURO6qrvSBJ79ZEbO7BCbp61zOc9BAAAo/pNKp6tjbNQQAAACjdU2uqk17mEAAAARO9002tU5/UEAAAAROd9Te9ZN7UIhAAEiSd6UjbVf7VMBERIRWd3EjMVPu1EAEhAAObqUmcROq1PGIiPJObrCXsVdeoXu8j7cTKrEjchJrUP/kRnuKb1lyckl7VATJlIhGN1VzMxT37M0PsJDTdtJ3O6Uv/7oEiKNveuO/0WFKJ7lQiRvukTnVRIkI0bTMSJddjJkM93clWa4QzTNuGncy2Zmd2aL7c3GRHZmZoiIh4h4u7t2epmoh4h3h3d3eHeKqJmYd5d3d3iHd3iImHZ3dw=="},
        };
        private readonly Dictionary<string,Texture2D> icons = new Dictionary<string,Texture2D>();
        private readonly List<Texture2D> textures = new List<Texture2D>();
        private readonly Dictionary<Activity,Texture2D> badges = new Dictionary<Activity,Texture2D>();
        private readonly Dictionary<Activity,GUIStyle> badgeStyles = new Dictionary<Activity,GUIStyle>();
        private Texture2D frame,head,row,idleRow,button,hover,pressed,gold,divider;
        private Font font;
        private bool artReady;
        private float scale=1f,previousScale=-1f;
        private GUIStyle windowStyle,frameStyle,headStyle,rowStyle,idleStyle,buttonStyle,
            titleStyle,sectionStyle,bodyStyle,nameStyle,mutedStyle,levelStyle,footerStyle,centerStyle,scrollbarStyle;
        private const float W=1120,H=760;
        private static readonly Color Ink=new Color(.94f,.88f,.76f,1f);
        private static readonly Color Gold=new Color(.88f,.73f,.47f,1f);
        private static readonly Color Muted=new Color(.74f,.68f,.58f,1f);

        private Texture2D TextureOf(int size,Color32[] pixels)
        {
            Texture2D t=new Texture2D(size,size,TextureFormat.RGBA32,false);
            textures.Add(t);t.SetPixels32(pixels);t.filterMode=FilterMode.Bilinear;
            t.wrapMode=TextureWrapMode.Clamp;t.Apply(false,true);return t;
        }
        private static byte Tone(int v){return (byte)Math.Max(0,Math.Min(255,v));}
        private Texture2D Solid(byte r,byte g,byte b){return TextureOf(1,new[]{new Color32(r,g,b,255)});}
        private Texture2D Bevel(int r,int g,int b,int er,int eg,int eb,bool ornate)
        {
            const int size=64;Color32[] p=new Color32[size*size];
            for(int y=0;y<size;y++)for(int x=0;x<size;x++){
                int dx=Math.Min(x,size-1-x),dy=Math.Min(y,size-1-y),d=Math.Min(dx,dy);
                int n=((x*73+y*131+x*y*17)&15)-7;
                int cr=r+n,cg=g+n,cb=b+n;
                if(d==0){cr=22;cg=17;cb=13;}
                else if(d==1||d==4){cr=er+n;cg=eg+n;cb=eb+n;}
                else if(d==2){cr=er/2;cg=eg/2;cb=eb/2;}
                else if(d==3){cr=r+25;cg=g+22;cb=b+16;}
                else if(d==5){cr=r-9;cg=g-9;cb=b-9;}
                if(ornate&&dx<14&&dy<14){
                    int diagonal=dx+dy;
                    if(diagonal>=9&&diagonal<=12){cr=er+24;cg=eg+18;cb=eb+7;}
                    if(diagonal==13||diagonal==8){cr=65;cg=46;cb=26;}
                    if((dx-6)*(dx-6)+(dy-6)*(dy-6)<=4){cr=198;cg=163;cb=106;}
                }
                p[y*size+x]=new Color32(Tone(cr),Tone(cg),Tone(cb),255);
            }
            return TextureOf(size,p);
        }
        private Texture2D Icon(string encoded)
        {
            byte[] raw=Convert.FromBase64String(encoded);
            const int n=24;
            if(raw.Length!=337||raw[0]!=n)throw new InvalidDataException("Invalid Guild icon");
            Color32[] pixels=new Color32[n*n];
            for(int y=0;y<n;y++)for(int x=0;x<n;x++){
                int pos=y*n+x,packed=raw[49+pos/2],p=1+3*(pos%2==0?packed>>4:packed&15);
                pixels[(n-1-y)*n+x]=new Color32(raw[p],raw[p+1],raw[p+2],255);
            }
            Texture2D t=TextureOf(n,pixels);t.filterMode=FilterMode.Point;return t;
        }
        private void EnsureArt()
        {
            if(artReady)return;
            frame=Bevel(39,35,32,151,111,63,true);head=Bevel(61,49,38,151,111,63,false);
            row=Bevel(47,42,37,106,82,57,false);idleRow=Bevel(60,40,35,152,92,58,false);
            button=Bevel(70,52,36,175,130,68,false);hover=Bevel(91,70,44,213,167,90,false);
            pressed=Bevel(52,41,31,171,126,69,false);
            gold=Solid(158,116,66);divider=Solid(96,76,53);
            foreach(var pair in IconData)icons.Add(pair.Key,Icon(pair.Value));
            foreach(Activity a in Enum.GetValues(typeof(Activity))){
                int r=61,g=58,b=52,er=133,eg=119,eb=94;
                if(a==Activity.Working||a==Activity.NotIdle){r=58;g=76;b=36;er=140;eg=155;eb=72;}
                else if(a==Activity.Moving||a==Activity.Assigned){r=88;g=66;b=35;er=186;eg=141;eb=70;}
                else if(a==Activity.Idle){r=99;g=45;b=36;er=190;eg=106;eb=76;}
                else if(a==Activity.Blocked){r=104;g=61;b=32;er=199;eg=132;eb=63;}
                badges.Add(a,Bevel(r,g,b,er,eg,eb,false));
            }
            try{font=Font.CreateDynamicFontFromOSFont("Georgia",18);}catch{font=null;}
            artReady=true;
        }
        private int Px(float n){return Math.Max(1,(int)Math.Round(n*scale));}
        private Rect R(float x,float y,float w,float h){return new Rect(x*scale,y*scale,w*scale,h*scale);}
        private GUIStyle Plate(Texture2D tex,int border)
        {
            GUIStyle s=new GUIStyle();s.normal.background=tex;s.hover.background=tex;
            s.active.background=tex;s.focused.background=tex;s.onNormal.background=tex;
            s.onHover.background=tex;s.onActive.background=tex;s.onFocused.background=tex;
            s.border=new RectOffset(border,border,border,border);s.padding=new RectOffset(0,0,0,0);
            return s;
        }
        private GUIStyle TextStyle(float size,Color color,FontStyle weight,TextAnchor anchor,bool wrap)
        {
            GUIStyle s=new GUIStyle(GUI.skin.label);
            s.font=font!=null?font:GUI.skin.font;s.fontSize=Px(size);s.fontStyle=weight;
            s.alignment=anchor;s.wordWrap=wrap;s.richText=false;s.clipping=TextClipping.Clip;
            s.normal.textColor=color;s.hover.textColor=color;s.active.textColor=color;s.focused.textColor=color;
            s.onNormal.textColor=color;s.padding=new RectOffset(0,0,0,0);
            return s;
        }
        private void EnsureStyles()
        {
            EnsureArt();if(Math.Abs(previousScale-scale)<.0001f)return;
            frameStyle=Plate(frame,14);windowStyle=Plate(frame,14);headStyle=Plate(head,7);
            rowStyle=Plate(row,7);idleStyle=Plate(idleRow,7);
            titleStyle=TextStyle(28,Ink,FontStyle.Bold,TextAnchor.MiddleCenter,false);
            sectionStyle=TextStyle(17,Gold,FontStyle.Bold,TextAnchor.MiddleLeft,false);
            bodyStyle=TextStyle(17,Ink,FontStyle.Normal,TextAnchor.UpperLeft,true);
            nameStyle=TextStyle(21,Ink,FontStyle.Bold,TextAnchor.MiddleLeft,false);
            mutedStyle=TextStyle(14,Muted,FontStyle.Normal,TextAnchor.UpperLeft,true);
            levelStyle=TextStyle(25,Ink,FontStyle.Bold,TextAnchor.MiddleCenter,false);
            footerStyle=TextStyle(14,Muted,FontStyle.Italic,TextAnchor.MiddleLeft,false);
            centerStyle=TextStyle(16,Ink,FontStyle.Bold,TextAnchor.MiddleCenter,true);
            buttonStyle=TextStyle(16,Ink,FontStyle.Bold,TextAnchor.MiddleCenter,false);
            buttonStyle.normal.background=button;buttonStyle.hover.background=hover;
            buttonStyle.active.background=pressed;buttonStyle.focused.background=button;
            buttonStyle.border=new RectOffset(7,7,7,7);
            scrollbarStyle=new GUIStyle(GUI.skin.verticalScrollbar);
            scrollbarStyle.fixedWidth=Px(18);
            badgeStyles.Clear();
            foreach(var pair in badges){
                GUIStyle s=TextStyle(16,Ink,FontStyle.Bold,TextAnchor.MiddleCenter,true);
                s.normal.background=pair.Value;s.border=new RectOffset(7,7,7,7);
                badgeStyles.Add(pair.Key,s);
            }
            previousScale=scale;
        }
        private void Box(float x,float y,float w,float h,GUIStyle style){GUI.Box(R(x,y,w,h),GUIContent.none,style);}
        private void Line(float x,float y,float w,float h,Texture2D tex){GUI.DrawTexture(R(x,y,w,h),tex);}
        private bool Toggle(float x,float y,float w,bool value,string label)
        {
            if(GUI.Button(R(x,y,w,34),"",GUIStyle.none)){value=!value;scroll=Vector2.zero;}
            Box(x+3,y+5,23,23,value?headStyle:rowStyle);
            if(value)GUI.Label(R(x+3,y+3,23,26),"✓",centerStyle);
            GUI.Label(R(x+34,y+4,w-38,28),label,bodyStyle);return value;
        }
        private static string Portrait(string role)
        {
            switch(role){
                case "Tragarz":return "porter";case "Ogrodnik":return "gardener";
                case "Rybak":return "fisher";case "Rzemieślnik":return "crafter";default:return "caretaker";
            }
        }
        private static string Place(string location)
        {
            string s=(location??"").ToLowerInvariant();
            if(s.Contains("kopal")||s.Contains("mine")||s.Contains("quarry"))return "mine";
            if(s.Contains("ogród")||s.Contains("garden")||s.Contains("winnic")||s.Contains("vineyard"))return "garden";
            if(s.Contains("staw")||s.Contains("lake")||s.Contains("fish")||s.Contains("dock"))return "dock";
            if(s.Contains("fabryk")||s.Contains("conveyor")||s.Contains("warehouse")||s.Contains("magazyn"))return "factory";
            return "workshop";
        }
        private void OnGUI()
        {
            if(!open)return;
            Color oldColor=GUI.color,oldContent=GUI.contentColor,oldBackground=GUI.backgroundColor;
            bool oldEnabled=GUI.enabled;
            try{
                scale=Math.Min(1.25f,Math.Min((Screen.width-24f)/W,(Screen.height-24f)/H));
                if(scale<.42f)return;
                GUI.color=Color.white;GUI.contentColor=Color.white;GUI.backgroundColor=Color.white;GUI.enabled=true;
                EnsureStyles();float w=W*scale,h=H*scale;
                GUI.Window(0x474B5A,new Rect((Screen.width-w)/2f,(Screen.height-h)/2f,w,h),DrawWindow,"",windowStyle);
            }catch(Exception ex){open=false;WarnOnce("gui:"+ex.Message,"ZombieGuild GUI: "+ex);}
            finally{GUI.color=oldColor;GUI.contentColor=oldContent;GUI.backgroundColor=oldBackground;GUI.enabled=oldEnabled;}
        }
        private void DrawWindow(int id)
        {
            Box(0,0,W,H,frameStyle);Box(18,19,1084,64,headStyle);
            GUI.DrawTexture(R(535,3,50,45),icons["skull"]);
            GUI.Label(R(26,45,1068,34),"Gildia Zombiaków  |  F7  |  0.1.3 alpha",titleStyle);
            idleOnly=Toggle(28,96,226,idleOnly,"Tylko bezczynne");
            details=Toggle(260,96,198,details,"Szczegóły");
            if(GUI.Button(R(789,94,146,36),"Odśwież",buttonStyle))nextRefresh=0f;
            if(GUI.Button(R(946,94,144,36),"Zamknij",buttonStyle))open=false;
            Line(29,194,1062,1.5f,gold);
            if(!ready||displayWorld==null){
                GUI.Label(R(30,145,1060,25),!ready?"Mod nieaktywny.":"Wczytaj zapis jednoosobowy / poczekaj na dane.",bodyStyle);
                GUI.Label(R(30,220,1060,100),message,bodyStyle);return;
            }
            int idle=0,unknown=0,blocked=0,missingLevel=0,missingName=0,visible=0;
            foreach(Row r in rows){
                if(r.Status==Activity.Idle)idle++;
                if(r.Status==Activity.Unknown)unknown++;
                if(r.Status==Activity.Blocked)blocked++;
                if(r.Level=="—")missingLevel++;
                if(String.IsNullOrEmpty(r.Name))missingName++;
                if(!idleOnly||r.Status==Activity.Idle)visible++;
            }
            GUI.Label(R(30,143,1060,24),"W rejestrze na scenach: "+rows.Count+"  |  Bezczynne: "+idle+
                "  |  Wstrzymane: "+blocked+"  |  Stan nieustalony: "+unknown,bodyStyle);
            string warning="";
            if(missingLevel>0)warning+="Brak odczytu poziomu: "+missingLevel+"  (— = brak danych)  ";
            if(missingName>0)warning+="Brak odczytu imienia: "+missingName+"  ";
            if(unresolved>0)warning+="Nieodczytane wpisy: "+unresolved;
            GUI.Label(R(30,169,1060,23),warning,mutedStyle);
            Box(28,205,1064,38,headStyle);
            GUI.Label(R(45,209,272,29),"Imię / rola",sectionStyle);
            GUI.Label(R(327,209,429,29),"Położenie / przydział",sectionStyle);
            GUI.Label(R(768,209,100,29),"Poziom",sectionStyle);
            GUI.Label(R(870,209,200,29),"Status",sectionStyle);
            float rowH=details?139:93;
            float contentH=Math.Max(455,visible*rowH+4);
            scroll=GUI.BeginScrollView(R(28,250,1064,455),scroll,R(0,0,1040,contentH),false,true);
            try{
                int i=0;
                foreach(Row r in rows){
                    if(idleOnly&&r.Status!=Activity.Idle)continue;
                    float y=i++*rowH;
                    // Rows outside the visible viewport have no interactive controls.
                    if(y*scale+rowH*scale<scroll.y||y*scale>scroll.y+455*scale)continue;
                    DrawRow(r,y,rowH);
                }
                if(visible==0)GUI.Label(R(14,15,1000,60),idleOnly?"Brak potwierdzonych bezczynnych zombiaków.":"Brak zombiaków w rejestrze na scenach.",bodyStyle);
            }finally{GUI.EndScrollView();}
            Line(29,712,1062,1.5f,gold);
            GUI.Label(R(35,718,1048,28),"Odczyt co 2 s tylko w otwartym panelu. Dane nie zmieniają gry.",footerStyle);
        }
        private void DrawRow(Row r,float y,float rowH)
        {
            Box(0,y,1040,rowH-5,r.Status==Activity.Idle?idleStyle:rowStyle);
            GUI.DrawTexture(R(12,y+10,65,65),icons[Portrait(r.Role)]);
            GUI.Label(R(87,y+8,193,27),r.Name??"Imię nieustalone",nameStyle);
            GUI.Label(R(88,y+38,190,20),r.Role,mutedStyle);
            GUI.Label(R(88,y+59,190,19),"#"+r.Id.Substring(0,Math.Min(8,r.Id.Length)),mutedStyle);
            Line(286,y+10,1,69,divider);
            GUI.DrawTexture(R(300,y+16,56,56),icons[Place(r.Location)]);
            GUI.Label(R(367,y+9,351,42),r.Location,bodyStyle);
            GUI.Label(R(367,y+52,351,30),"Przydział: "+r.Station,mutedStyle);
            Line(725,y+10,1,69,divider);Line(816,y+10,1,69,divider);
            GUI.Label(R(734,y+10,76,64),r.Level,levelStyle);
            GUI.Label(R(826,y+23,200,41),StatusName(r.Status),badgeStyles[r.Status]);
            if(details){
                Line(12,y+88,1016,1,divider);
                GUI.Label(R(14,y+93,1009,39),"ID: "+r.Id+" | Stan: "+(String.IsNullOrEmpty(r.NativeState)?"—":r.NativeState)+
                    " | "+r.Reason+" | Klucz imienia: "+(r.RawName??"—")+" | Pole: "+(r.NameSource??"—"),mutedStyle);
            }
        }
        private void OnDestroy()
        {
            foreach(Texture2D t in textures)if(t!=null)UnityEngine.Object.Destroy(t);
            if(font!=null)UnityEngine.Object.Destroy(font);
        }
    }
}
