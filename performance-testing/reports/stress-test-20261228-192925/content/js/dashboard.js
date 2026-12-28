/*
   Licensed to the Apache Software Foundation (ASF) under one or more
   contributor license agreements.  See the NOTICE file distributed with
   this work for additional information regarding copyright ownership.
   The ASF licenses this file to You under the Apache License, Version 2.0
   (the "License"); you may not use this file except in compliance with
   the License.  You may obtain a copy of the License at

       http://www.apache.org/licenses/LICENSE-2.0

   Unless required by applicable law or agreed to in writing, software
   distributed under the License is distributed on an "AS IS" BASIS,
   WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
   See the License for the specific language governing permissions and
   limitations under the License.
*/
var showControllersOnly = false;
var seriesFilter = "";
var filtersOnlySampleSeries = true;

/*
 * Add header in statistics table to group metrics by category
 * format
 *
 */
function summaryTableHeader(header) {
    var newRow = header.insertRow(-1);
    newRow.className = "tablesorter-no-sort";
    var cell = document.createElement('th');
    cell.setAttribute("data-sorter", false);
    cell.colSpan = 1;
    cell.innerHTML = "Requests";
    newRow.appendChild(cell);

    cell = document.createElement('th');
    cell.setAttribute("data-sorter", false);
    cell.colSpan = 3;
    cell.innerHTML = "Executions";
    newRow.appendChild(cell);

    cell = document.createElement('th');
    cell.setAttribute("data-sorter", false);
    cell.colSpan = 7;
    cell.innerHTML = "Response Times (ms)";
    newRow.appendChild(cell);

    cell = document.createElement('th');
    cell.setAttribute("data-sorter", false);
    cell.colSpan = 1;
    cell.innerHTML = "Throughput";
    newRow.appendChild(cell);

    cell = document.createElement('th');
    cell.setAttribute("data-sorter", false);
    cell.colSpan = 2;
    cell.innerHTML = "Network (KB/sec)";
    newRow.appendChild(cell);
}

/*
 * Populates the table identified by id parameter with the specified data and
 * format
 *
 */
function createTable(table, info, formatter, defaultSorts, seriesIndex, headerCreator) {
    var tableRef = table[0];

    // Create header and populate it with data.titles array
    var header = tableRef.createTHead();

    // Call callback is available
    if(headerCreator) {
        headerCreator(header);
    }

    var newRow = header.insertRow(-1);
    for (var index = 0; index < info.titles.length; index++) {
        var cell = document.createElement('th');
        cell.innerHTML = info.titles[index];
        newRow.appendChild(cell);
    }

    var tBody;

    // Create overall body if defined
    if(info.overall){
        tBody = document.createElement('tbody');
        tBody.className = "tablesorter-no-sort";
        tableRef.appendChild(tBody);
        var newRow = tBody.insertRow(-1);
        var data = info.overall.data;
        for(var index=0;index < data.length; index++){
            var cell = newRow.insertCell(-1);
            cell.innerHTML = formatter ? formatter(index, data[index]): data[index];
        }
    }

    // Create regular body
    tBody = document.createElement('tbody');
    tableRef.appendChild(tBody);

    var regexp;
    if(seriesFilter) {
        regexp = new RegExp(seriesFilter, 'i');
    }
    // Populate body with data.items array
    for(var index=0; index < info.items.length; index++){
        var item = info.items[index];
        if((!regexp || filtersOnlySampleSeries && !info.supportsControllersDiscrimination || regexp.test(item.data[seriesIndex]))
                &&
                (!showControllersOnly || !info.supportsControllersDiscrimination || item.isController)){
            if(item.data.length > 0) {
                var newRow = tBody.insertRow(-1);
                for(var col=0; col < item.data.length; col++){
                    var cell = newRow.insertCell(-1);
                    cell.innerHTML = formatter ? formatter(col, item.data[col]) : item.data[col];
                }
            }
        }
    }

    // Add support of columns sort
    table.tablesorter({sortList : defaultSorts});
}

$(document).ready(function() {

    // Customize table sorter default options
    $.extend( $.tablesorter.defaults, {
        theme: 'blue',
        cssInfoBlock: "tablesorter-no-sort",
        widthFixed: true,
        widgets: ['zebra']
    });

    var data = {"OkPercent": 100.0, "KoPercent": 0.0};
    var dataset = [
        {
            "label" : "FAIL",
            "data" : data.KoPercent,
            "color" : "#FF6347"
        },
        {
            "label" : "PASS",
            "data" : data.OkPercent,
            "color" : "#9ACD32"
        }];
    $.plot($("#flot-requests-summary"), dataset, {
        series : {
            pie : {
                show : true,
                radius : 1,
                label : {
                    show : true,
                    radius : 3 / 4,
                    formatter : function(label, series) {
                        return '<div style="font-size:8pt;text-align:center;padding:2px;color:white;">'
                            + label
                            + '<br/>'
                            + Math.round10(series.percent, -2)
                            + '%</div>';
                    },
                    background : {
                        opacity : 0.5,
                        color : '#000'
                    }
                }
            }
        },
        legend : {
            show : true
        }
    });

    // Creates APDEX table
    createTable($("#apdexTable"), {"supportsControllersDiscrimination": true, "overall": {"data": [0.9757621189405298, 500, 1500, "Total"], "isController": false}, "titles": ["Apdex", "T (Toleration threshold)", "F (Frustration threshold)", "Label"], "items": [{"data": [0.9659090909090909, 500, 1500, "API 02 - POST /api/data/import (Noisy PNG)"], "isController": false}, {"data": [0.9607142857142857, 500, 1500, "API 05 - POST /api/predictions (DnCNN)"], "isController": false}, {"data": [0.95, 500, 1500, "Keycloak 03 - POST Token Exchange"], "isController": false}, {"data": [0.7636363636363637, 500, 1500, "Keycloak 02 - POST Credentials"], "isController": false}, {"data": [0.9869325997248969, 500, 1500, "API 03 - GET /api/images/{id}"], "isController": false}, {"data": [0.9901832460732984, 500, 1500, "API 01 - GET /api/models"], "isController": false}, {"data": [0.9895988112927192, 500, 1500, "API 12 - GET /api/predictions?limit=20"], "isController": false}, {"data": [0.9864864864864865, 500, 1500, "API 13 - GET /api/observations?limit=20"], "isController": false}, {"data": [0.9897810218978103, 500, 1500, "API 06 - GET /api/predictions/{id}"], "isController": false}, {"data": [0.9045454545454545, 500, 1500, "Keycloak 01 - GET OIDC Authorize (PKCE S256)"], "isController": false}, {"data": [0.9852112676056338, 500, 1500, "API 04 - GET /api/images/{id}/content"], "isController": false}]}, function(index, item){
        switch(index){
            case 0:
                item = item.toFixed(3);
                break;
            case 1:
            case 2:
                item = formatDuration(item);
                break;
        }
        return item;
    }, [[0, 0]], 3);

    // Create statistics table
    createTable($("#statisticsTable"), {"supportsControllersDiscrimination": true, "overall": {"data": ["Total", 6003, 0, 0.0, 114.08129268698991, 4, 3828, 32.0, 306.0, 470.0, 1022.0, 67.34199367301609, 331.18238053470867, 206.05120376758433], "isController": false}, "titles": ["Label", "#Samples", "FAIL", "Error %", "Average", "Min", "Max", "Median", "90th pct", "95th pct", "99th pct", "Transactions/s", "Received", "Sent"], "items": [{"data": ["API 02 - POST /api/data/import (Noisy PNG)", 748, 0, 0.0, 145.13636363636374, 9, 2044, 46.0, 400.0, 562.7499999999998, 1246.1799999999998, 8.568548387096774, 7.9910412561858495, 129.89703091708097], "isController": false}, {"data": ["API 05 - POST /api/predictions (DnCNN)", 700, 0, 0.0, 150.6785714285714, 10, 1500, 55.0, 443.0, 602.299999999999, 1136.7200000000003, 8.108421174562725, 7.918380053283911, 12.384346403336036], "isController": false}, {"data": ["Keycloak 03 - POST Token Exchange", 110, 0, 0.0, 162.8636363636363, 10, 1577, 58.0, 491.6000000000002, 652.1499999999999, 1503.1900000000005, 1.4522218995062446, 5.024631044873657, 0.7870929240487947], "isController": false}, {"data": ["Keycloak 02 - POST Credentials", 110, 0, 0.0, 633.8181818181819, 43, 3828, 311.0, 1600.4000000000003, 3077.0999999999995, 3816.34, 1.456066502528261, 2.317762108516665, 2.5426095938236304], "isController": false}, {"data": ["API 03 - GET /api/images/{id}", 727, 0, 0.0, 79.78129298486928, 4, 985, 19.0, 238.60000000000014, 364.20000000000005, 772.8800000000001, 8.373453732924835, 7.318459840967727, 11.325423261817281], "isController": false}, {"data": ["API 01 - GET /api/models", 764, 0, 0.0, 87.26178010471209, 6, 943, 26.0, 241.0, 356.75, 714.800000000002, 8.730630342368697, 10.324993500594232, 11.493056349133795], "isController": false}, {"data": ["API 12 - GET /api/predictions?limit=20", 673, 0, 0.0, 90.24368499257059, 5, 1229, 28.0, 242.0, 360.1999999999998, 949.56, 7.911504008652105, 82.76564070471751, 10.522918417757976], "isController": false}, {"data": ["API 13 - GET /api/observations?limit=20", 666, 0, 0.0, 82.05855855855847, 5, 1042, 25.0, 219.60000000000014, 347.1999999999998, 742.6600000000001, 7.792390134319278, 88.23529210128352, 10.372097415114428], "isController": false}, {"data": ["API 06 - GET /api/predictions/{id}", 685, 0, 0.0, 80.99854014598539, 5, 1323, 23.0, 233.79999999999995, 336.3999999999992, 723.9199999999996, 7.98479973889122, 7.215563820843242, 10.838741833065232], "isController": false}, {"data": ["Keycloak 01 - GET OIDC Authorize (PKCE S256)", 110, 0, 0.0, 281.60909090909087, 18, 1895, 158.5, 808.4000000000001, 1053.3499999999992, 1825.8100000000004, 1.4783952691351387, 11.938514296754251, 0.5529544805456622], "isController": false}, {"data": ["API 04 - GET /api/images/{id}/content", 710, 0, 0.0, 79.77887323943666, 5, 1094, 21.0, 223.39999999999986, 366.64999999999884, 766.2299999999999, 8.197667705807644, 114.96748625303083, 11.151710072451218], "isController": false}]}, function(index, item){
        switch(index){
            // Errors pct
            case 3:
                item = item.toFixed(2) + '%';
                break;
            // Mean
            case 4:
            // Mean
            case 7:
            // Median
            case 8:
            // Percentile 1
            case 9:
            // Percentile 2
            case 10:
            // Percentile 3
            case 11:
            // Throughput
            case 12:
            // Kbytes/s
            case 13:
            // Sent Kbytes/s
                item = item.toFixed(2);
                break;
        }
        return item;
    }, [[0, 0]], 0, summaryTableHeader);

    // Create error table
    createTable($("#errorsTable"), {"supportsControllersDiscrimination": false, "titles": ["Type of error", "Number of errors", "% in errors", "% in all samples"], "items": []}, function(index, item){
        switch(index){
            case 2:
            case 3:
                item = item.toFixed(2) + '%';
                break;
        }
        return item;
    }, [[1, 1]]);

        // Create top5 errors by sampler
    createTable($("#top5ErrorsBySamplerTable"), {"supportsControllersDiscrimination": false, "overall": {"data": ["Total", 6003, 0, "", "", "", "", "", "", "", "", "", ""], "isController": false}, "titles": ["Sample", "#Samples", "#Errors", "Error", "#Errors", "Error", "#Errors", "Error", "#Errors", "Error", "#Errors", "Error", "#Errors"], "items": [{"data": [], "isController": false}, {"data": [], "isController": false}, {"data": [], "isController": false}, {"data": [], "isController": false}, {"data": [], "isController": false}, {"data": [], "isController": false}, {"data": [], "isController": false}, {"data": [], "isController": false}, {"data": [], "isController": false}, {"data": [], "isController": false}, {"data": [], "isController": false}]}, function(index, item){
        return item;
    }, [[0, 0]], 0);

});
